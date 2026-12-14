"""Earth Engine expressions: Sentinel-2 (mask, indices, composites), CORINE, DEM, ERA5-Land, SoilGrids.

Only the "lazy" Earth Engine images are built here; the actual download is in download.py.
"""
import ee
import pandas as pd
from shapely.geometry import mapping

CS_PLUS = "GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED"
INDEX_BANDS = {  # name: (NIR or "positive" band, "negative" band)
    "nbr": ("B8A", "B12"),
    "ndvi": ("B8", "B4"),
    "ndmi": ("B8A", "B11"),
}
BANDS_10M = ("B2", "B3", "B4", "B8")


def to_ee_geometry(geom, crs, simplify_m=100):
    """Shapely geometry (metric CRS) -> ee.Geometry in WGS84, simplified to keep the requests light."""
    import geopandas as gpd
    g = gpd.GeoSeries([geom.simplify(simplify_m)], crs=crs).to_crs("EPSG:4326").iloc[0]
    return ee.Geometry(mapping(g))


def _target_projection(grid):
    return ee.Projection(grid.crs, [grid.res, 0, grid.x0, 0, -grid.res, grid.y0])


def s2_collection(cfg, grid, region, start, end):
    """Masked Sentinel-2 L2A collection (SCL + Cloud Score+), reflectance 0–1, at 20 m on the grid."""
    s2 = cfg["sentinel2"]
    col = (ee.ImageCollection(s2["collection"])
           .filterBounds(region)
           .filterDate(start, end)
           .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", s2["max_scene_cloud"])))
    if s2["cloud_score_plus"]:
        col = col.linkCollection(ee.ImageCollection(CS_PLUS), ["cs_cdf"])
    proj = _target_projection(grid)
    scl_valid = s2["scl_valid"]

    def prep(img):
        scl = img.select("SCL")
        valid = scl.remap(scl_valid, [1] * len(scl_valid), 0)
        if s2["cloud_score_plus"]:
            valid = valid.And(img.select("cs_cdf").gte(s2["cs_threshold"]))
        refl = img.select(["B2", "B3", "B4", "B8", "B8A", "B11", "B12"]).divide(10000)
        b10 = refl.select(list(BANDS_10M))
        if s2["aggregate_10m"]:
            # from 10 to 20 m with the mean of the 4 sub-pixels (the "aggregation" seen in class)
            b10 = b10.reduceResolution(ee.Reducer.mean(), maxPixels=16).reproject(proj)
        # SCL classes used for ground cover: 5 = bare soil, 2 = dark areas (ash, char)
        cover = ee.Image.cat([scl.eq(5).rename("bare"), scl.eq(2).rename("dark")])
        out = b10.addBands(refl.select(["B8A", "B11", "B12"])).addBands(cover)
        return out.updateMask(valid).copyProperties(img, ["system:time_start"])

    return col.map(prep)


def add_indices(img):
    bands = [img.normalizedDifference(list(pair)).rename(name) for name, pair in INDEX_BANDS.items()]
    return ee.Image.cat(bands)


def monthly_index_composite(cfg, grid, region, month_start):
    """Median composite of one month: indices x10000 (int16, -32768 = no data) + number of valid observations.

    Returns (image, number of scenes in the month).
    """
    t0 = pd.Timestamp(month_start)
    t1 = t0 + pd.offsets.MonthBegin(1)
    col = s2_collection(cfg, grid, region, str(t0.date()), str(t1.date()))
    n_scenes = col.size().getInfo()
    if n_scenes == 0:
        return None, 0
    idx = col.map(add_indices)
    names = cfg["sentinel2"]["indices"]
    comp = (idx.select(names).median()
            .multiply(cfg["sentinel2"]["scale_factor"]).round()
            .unmask(-32768).toInt16())
    nobs = idx.select(names[0]).count().unmask(0).toInt16().rename("nobs")
    return comp.addBands(nobs), n_scenes


def monthly_soil_composite(cfg, grid, region, month_start):
    """Monthly ground-cover composite (int16, x10000):

    - bsi: Bare Soil Index = ((B11 + B4) - (B8A + B2)) / ((B11 + B4) + (B8A + B2)), median of the month;
    - bare_frac: fraction of the valid observations classified as "not vegetated" (SCL 5);
    - dark_frac: fraction of the valid observations classified as "dark area" (SCL 2: ash and char after the fire).
    """
    t0 = pd.Timestamp(month_start)
    t1 = t0 + pd.offsets.MonthBegin(1)
    col = s2_collection(cfg, grid, region, str(t0.date()), str(t1.date()))
    n_scenes = col.size().getInfo()
    if n_scenes == 0:
        return None, 0

    def bsi(img):
        a = img.select("B11").add(img.select("B4"))
        b = img.select("B8A").add(img.select("B2"))
        return a.subtract(b).divide(a.add(b)).rename("bsi")

    comp = ee.Image.cat([
        col.map(bsi).median(),
        col.select("bare").mean().rename("bare_frac"),
        col.select("dark").mean().rename("dark_frac"),
    ]).multiply(10000).round().unmask(-32768).toInt16()
    nobs = col.select("bare").count().unmask(0).toInt16().rename("nobs")
    return comp.addBands(nobs), n_scenes


def reflectance_composite(cfg, grid, region, years, season):
    """Median reflectance composite (x10000, int16) over a seasonal window of one or more years."""
    cols = [s2_collection(cfg, grid, region, f"{y}-{season[0]}", str((pd.Timestamp(f"{y}-{season[1]}") + pd.Timedelta(days=1)).date()))
            for y in years]
    col = cols[0]
    for c in cols[1:]:
        col = col.merge(c)
    bands = cfg["reference_composites"]["bands"]
    comp = col.select(bands).median().multiply(10000).round().unmask(-32768).toInt16()
    nobs = col.select("B12").count().unmask(0).toInt16().rename("nobs")
    return comp.addBands(nobs)


def corine(cfg):
    return ee.Image(cfg["ancillary"]["corine"]).select("landcover").unmask(0).toInt16()


def dem(cfg, region):
    """Elevation (m), slope (degrees x100) and aspect (degrees x10) from the 30 m Copernicus DEM."""
    col = ee.ImageCollection(cfg["ancillary"]["dem"]).filterBounds(region).select("DEM")
    elev = col.mosaic().setDefaultProjection(col.first().projection())
    terrain = ee.Terrain.products(elev)
    return ee.Image.cat([
        terrain.select("DEM").round().rename("elevation"),
        terrain.select("slope").multiply(100).round().rename("slope_x100"),
        terrain.select("aspect").multiply(10).round().rename("aspect_x10"),
    ]).resample("bilinear").unmask(-32768).toInt16()


def era5_monthly(cfg, region, end):
    """Monthly ERA5-Land series averaged over the burnt area: precipitation (mm) and temperature (°C)."""
    col = (ee.ImageCollection(cfg["ancillary"]["era5"])
           .filterDate(cfg["ancillary"]["era5_start"], end)
           .select(["total_precipitation_sum", "temperature_2m"]))

    def reduce(img):
        stats = img.reduceRegion(ee.Reducer.mean(), region, scale=11132, bestEffort=True)
        return ee.Feature(None, stats).set("date", img.date().format("YYYY-MM-dd"))

    feats = col.map(reduce).getInfo()["features"]
    df = pd.DataFrame([f["properties"] for f in feats])
    df["date"] = pd.to_datetime(df["date"])
    df["precip_mm"] = df.pop("total_precipitation_sum") * 1000
    df["t2m_c"] = df.pop("temperature_2m") - 273.15
    return df.set_index("date").sort_index()


SOIL_PROPS = ["clay", "sand", "soc", "cfvo"]   # clay, sand, organic carbon, coarse fragments


def soilgrids(prop):
    """SoilGrids 2.0 (ISRIC, 250 m): weighted mean over 0–15 cm (layers 0–5 and 5–15 cm, weights 5 and 10).

    Native units: clay/sand g/kg, soc dg/kg, cfvo cm3/dm3 (all = physical value x 10).
    The first two bands of the asset are the 0–5 and 5–15 cm layers.
    """
    img = ee.Image(f"projects/soilgrids-isric/{prop}_mean")
    top = img.select(0).multiply(5).add(img.select(1).multiply(10)).divide(15)
    # sameFootprint=False: with the asset footprint (global Mollweide) computePixels returned everything masked
    return top.resample("bilinear").round().unmask(-32768, False).toInt16().rename(prop)


def era5_precip_maps(cfg, hydro_years=(2024, 2025, 2026), clim=(1991, 2020)):
    """Total precipitation (mm) per hydrological year (Oct–Sep) on the ERA5-Land cells, plus the 1991–2020 mean.

    No resampling (nearest neighbour): each ERA5 cell stays visible as a block.
    """
    col = ee.ImageCollection(cfg["ancillary"]["era5"]).select("total_precipitation_sum")
    bands = [col.filterDate(f"{y - 1}-10-01", f"{y}-10-01").sum().multiply(1000).rename(f"P_{y}") for y in hydro_years]
    clim_img = (col.filterDate(f"{clim[0] - 1}-10-01", f"{clim[1]}-10-01").sum()
                .multiply(1000).divide(clim[1] - clim[0] + 1).rename("P_clim"))
    return ee.Image.cat(bands + [clim_img]).round().unmask(-32768).toInt16()
