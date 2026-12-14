"""Reading of the downloaded rasters and masks on the project grid."""
import geopandas as gpd
import numpy as np
import rasterio
import xarray as xr
from rasterio.features import rasterize

from .aoi import Grid

# Grouping of the CORINE classes found in the area (3-digit CLC codes)
CORINE_GROUPS = {
    "Broadleaf forest": [311],
    "Coniferous forest": [312],
    "Mixed forest": [313],
    "Shrubland and maquis": [322, 323, 324],
    "Grassland and pasture": [231, 321],
    "Agricultural": [211, 212, 213, 221, 222, 223, 241, 242, 243, 244],
}
NATURAL_GROUPS = ["Broadleaf forest", "Coniferous forest", "Mixed forest", "Shrubland and maquis", "Grassland and pasture"]
OTHER_GROUP = "Other"


def load_grid(cfg):
    return Grid.load(cfg["paths"]["processed"] / "grid.json")


def coords(grid):
    x = grid.x0 + grid.res * (np.arange(grid.width) + 0.5)
    y = grid.y0 - grid.res * (np.arange(grid.height) + 0.5)
    return {"y": y, "x": x}


def read_raster(path, grid, scale=None):
    """Project GeoTIFF -> xr.Dataset (one variable per band, nodata -> NaN, values / scale).

    The `nobs` band (number of observations) is not scaled.
    """
    with rasterio.open(path) as src:
        data = src.read().astype("float32")
        names = [d or f"b{i + 1}" for i, d in enumerate(src.descriptions)]
        nodata, tags = src.nodata, src.tags()
    if nodata is not None:
        data[data == nodata] = np.nan
    ds = xr.Dataset({n: (("y", "x"), a) for n, a in zip(names, data)}, coords=coords(grid))
    if scale:
        for n in ds.data_vars:
            if n != "nobs":
                ds[n] = ds[n] / scale
    ds.attrs = tags
    return ds


def load_reflectance(cfg, grid, which):
    """'pre' or 'post' reflectance composite (0–1) with NBR and NDVI (B8A instead of B8, which is not in the composite)."""
    ds = read_raster(cfg["paths"]["processed"] / f"s2_reflectance_{which}.tif", grid, scale=10000)
    nd = lambda a, b: ((a - b) / (a + b)).where((a + b) > 0)
    ds["nbr"] = nd(ds.B8A, ds.B12)
    ds["ndvi"] = nd(ds.B8A, ds.B4)
    return ds


def rasterize_geoms(geoms, grid):
    geoms = [g for g in geoms if g is not None and not g.is_empty]
    if not geoms:
        return xr.DataArray(np.zeros((grid.height, grid.width), bool), coords=coords(grid), dims=("y", "x"))
    arr = rasterize([(g, 1) for g in geoms], out_shape=(grid.height, grid.width),
                    transform=grid.transform, fill=0, dtype="uint8")
    return xr.DataArray(arr.astype(bool), coords=coords(grid), dims=("y", "x"))


def load_masks(cfg, grid, control_inner_m=500):
    """Boolean masks: burnt area, previous event, control ring (from `control_inner_m` m out to the buffer)."""
    gpkg = cfg["paths"]["processed"] / "ems_perimeter.gpkg"
    burn = gpd.read_file(gpkg, layer="burnt_area")
    try:
        prev = gpd.read_file(gpkg, layer="previous_event")
    except Exception:
        prev = burn.iloc[:0]
    union = burn.union_all()
    excluded = union.buffer(control_inner_m)
    if len(prev):
        excluded = excluded.union(prev.union_all())
    ring = union.buffer(cfg["grid"]["buffer_m"]).difference(excluded)
    masks = xr.Dataset({
        "burn": rasterize_geoms([union], grid),
        "previous": rasterize_geoms(list(prev.geometry), grid),
        "ring": rasterize_geoms([ring], grid),
    })
    return masks, burn


def load_corine(cfg, grid):
    """CORINE classes (codes) and vegetation groups as a DataArray of strings."""
    lc = read_raster(cfg["paths"]["processed"] / "corine_2018.tif", grid)["landcover"]
    vals = lc.values
    garr = np.full(vals.shape, OTHER_GROUP, dtype=object)
    for name, codes in CORINE_GROUPS.items():
        garr[np.isin(vals, codes)] = name
    group = xr.DataArray(garr, coords=lc.coords, dims=lc.dims, name="veg_group")
    return lc, group


def write_raster(ds, path, grid, dtype="float32", nodata=np.nan):
    """Save the variables of an xr.Dataset (y, x) to a multi-band GeoTIFF on the project grid."""
    names = list(ds.data_vars)
    profile = dict(driver="GTiff", width=grid.width, height=grid.height, count=len(names), dtype=dtype,
                   crs=grid.crs, transform=grid.transform, nodata=nodata, compress="deflate", tiled=True)
    with rasterio.open(path, "w", **profile) as dst:
        for i, n in enumerate(names, start=1):
            dst.write(ds[n].values.astype(dtype), i)
            dst.set_band_description(i, n)
        dst.update_tags(**{k: str(v) for k, v in ds.attrs.items()})
    return path
