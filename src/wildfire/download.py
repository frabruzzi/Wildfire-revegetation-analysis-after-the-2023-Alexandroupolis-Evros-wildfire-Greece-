"""Download of Earth Engine images on the project grid, block by block, into local GeoTIFFs.

ee.data.computePixels is used: each request returns one block of the grid as a numpy array.
The blocks are downloaded in parallel and written into a single compressed GeoTIFF.
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import ee
import numpy as np
import pandas as pd
import rasterio
from tqdm.auto import tqdm

from . import gee_data

NODATA = -32768


MIN_SPLIT_PX = 128   # minimum size of the sub-blocks when GEE runs out of memory
MEMORY_ERRORS = ("memory limit", "User memory")
RETRIABLE_ERRORS = ("Too many", "429", "quota", "rate", "503", "500", "timed out", "deadline")


def _request(image, band_ids, grid, block, tries=6):
    """One computePixels request, retried on temporary errors."""
    col, row, w, h = block
    request = {"expression": image, "fileFormat": "NUMPY_NDARRAY", "bandIds": band_ids,
               "grid": grid.ee_grid(col, row, w, h)}
    for attempt in range(tries):
        try:
            arr = ee.data.computePixels(request)
            return np.stack([arr[b] for b in band_ids])
        except ee.EEException as err:
            msg = str(err)
            if any(s in msg for s in MEMORY_ERRORS) or not any(s in msg for s in RETRIABLE_ERRORS) or attempt == tries - 1:
                raise
            time.sleep(min(2 ** attempt * 5, 120))


def _split_fetch(image, band_ids, grid, block):
    """Download one block; if GEE runs out of memory, split it in 4 and reassemble it (down to MIN_SPLIT_PX)."""
    col, row, w, h = block
    try:
        return _request(image, band_ids, grid, block)
    except ee.EEException as err:
        if not any(s in str(err) for s in MEMORY_ERRORS) or max(w, h) <= MIN_SPLIT_PX:
            raise
    out = np.empty((len(band_ids), h, w), dtype=np.int32)
    w1, h1 = (w + 1) // 2, (h + 1) // 2
    for dc, sw in ((0, w1), (w1, w - w1)):
        for dr, sh in ((0, h1), (h1, h - h1)):
            if sw and sh:
                out[:, dr:dr + sh, dc:dc + sw] = _split_fetch(image, band_ids, grid, (col + dc, row + dr, sw, sh))
    return out


def _fetch_block(image, band_ids, grid, block):
    try:
        return block, _split_fetch(image, band_ids, grid, block)
    except ee.EEException as err:
        raise RuntimeError(f"Block {block} failed: {err}\n"
                           "If the error is about memory or computation time, reduce download.tile_px in config.yaml.") from err


def download_image(image, band_ids, grid, path, cfg, tags=None, dtype="int16", nodata=NODATA, desc=None):
    """Download `image` (bands `band_ids`) over the whole grid and save it to `path` (GeoTIFF).

    A temporary file is written first and renamed at the end: an existing file is always complete,
    so if the script stops, running it again resumes from where it stopped.
    """
    if path.exists():
        return path
    tmp = path.with_suffix(".part.tif")
    profile = dict(driver="GTiff", width=grid.width, height=grid.height, count=len(band_ids), dtype=dtype,
                   crs=grid.crs, transform=grid.transform, nodata=nodata, compress="deflate", predictor=2,
                   tiled=True, blockxsize=256, blockysize=256, BIGTIFF="IF_SAFER")
    blocks = list(grid.tiles(cfg["download"]["tile_px"]))
    with rasterio.open(tmp, "w", **profile) as dst:
        with ThreadPoolExecutor(cfg["download"]["workers"]) as pool:
            futures = [pool.submit(_fetch_block, image, band_ids, grid, b) for b in blocks]
            for fut in tqdm(as_completed(futures), total=len(futures), desc=desc or path.name, leave=False):
                (col, row, w, h), data = fut.result()
                dst.write(data.astype(dtype), window=rasterio.windows.Window(col, row, w, h))
        for i, b in enumerate(band_ids, start=1):
            dst.set_band_description(i, b)
        if tags:
            dst.update_tags(**{k: str(v) for k, v in tags.items()})
    tmp.replace(path)
    return path


def months(cfg):
    s2 = cfg["sentinel2"]
    return pd.date_range(s2["start"], pd.Timestamp(s2["end"]) - pd.Timedelta(days=1), freq="MS")


def download_monthly(cfg, grid, region, product="indices"):
    """Monthly composites (one GeoTIFF per month) and a summary table of the scenes.

    product="indices": NBR, NDVI, NDMI (folder paths.monthly)
    product="soil":    BSI, bare-soil and dark-area fractions from SCL (folder paths.monthly_soil)
    """
    if product == "indices":
        out_dir, bands = cfg["paths"]["monthly"], cfg["sentinel2"]["indices"] + ["nobs"]
        make = gee_data.monthly_index_composite
    else:
        out_dir, bands = cfg["paths"]["monthly_soil"], ["bsi", "bare_frac", "dark_frac", "nobs"]
        make = gee_data.monthly_soil_composite
    log_path = out_dir / "inventory.csv"
    log = pd.read_csv(log_path, parse_dates=["month"]).set_index("month") if log_path.exists() else pd.DataFrame()
    for m in tqdm(months(cfg), desc=f"Sentinel-2 months ({product})"):
        path = out_dir / f"s2_{product}_{m:%Y-%m}.tif"
        if path.exists() or (m in log.index and log.loc[m, "n_scenes"] == 0):
            continue
        image, n = make(cfg, grid, region, m)
        if image is not None:
            download_image(image, bands, grid, path, cfg, desc=f"{m:%Y-%m}",
                           tags={"month": f"{m:%Y-%m}", "n_scenes": n, "scale_factor": cfg["sentinel2"]["scale_factor"],
                                 "collection": cfg["sentinel2"]["collection"]})
        log.loc[m, "n_scenes"] = n
        log.loc[m, "file"] = path.name if n else ""
        log.rename_axis("month").sort_index().to_csv(log_path)
    return log


def download_reference(cfg, grid, region):
    """Pre- and post-fire reflectance composites (for RGB and visual checks)."""
    rc = cfg["reference_composites"]
    paths = {}
    for name in ("pre", "post"):
        path = cfg["paths"]["processed"] / f"s2_reflectance_{name}.tif"
        img = gee_data.reflectance_composite(cfg, grid, region, rc[name]["years"], rc[name]["season"])
        paths[name] = download_image(img, rc["bands"] + ["nobs"], grid, path, cfg, desc=f"reflectance {name}",
                                     tags={"years": rc[name]["years"], "season": rc[name]["season"], "scale_factor": 10000})
    return paths


def download_ancillary(cfg, grid, region, burn_region):
    """CORINE, DEM, SoilGrids and ERA5-Land maps on the grid; ERA5-Land series averaged over the burnt area."""
    out = cfg["paths"]["processed"]
    paths = {
        "corine": download_image(gee_data.corine(cfg), ["landcover"], grid, out / "corine_2018.tif", cfg,
                                 nodata=0, desc="CORINE 2018"),
        "dem": download_image(gee_data.dem(cfg, region), ["elevation", "slope_x100", "aspect_x10"], grid,
                              out / "dem_copernicus30.tif", cfg, desc="DEM"),
    }
    # Data used to test whether soil and rainfall can explain spatial differences in recovery (notebook 03, section 9)
    paths["soilgrids"] = download_image(ee.Image.cat([gee_data.soilgrids(p) for p in gee_data.SOIL_PROPS]),
                                        gee_data.SOIL_PROPS, grid, out / "soilgrids_0-15cm.tif", cfg, desc="SoilGrids")
    years = (2024, 2025, 2026)
    paths["era5_maps"] = download_image(gee_data.era5_precip_maps(cfg, years), [f"P_{y}" for y in years] + ["P_clim"],
                                        grid, out / "era5land_precip_maps.tif", cfg, desc="ERA5 maps")
    era5_path = out / "era5land_monthly.csv"
    if not era5_path.exists():
        gee_data.era5_monthly(cfg, burn_region, cfg["sentinel2"]["end"]).to_csv(era5_path)
    paths["era5"] = era5_path
    return paths
