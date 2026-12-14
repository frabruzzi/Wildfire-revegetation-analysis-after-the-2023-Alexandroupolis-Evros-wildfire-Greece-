"""Download all the project data from Google Earth Engine.

Usage (from the project root, with the environment active):
    python scripts/01_download_data.py              # everything
    python scripts/01_download_data.py --only aoi reference
    python scripts/01_download_data.py --only ancillary soil   # data added for the recovery notebook
The script can be stopped and run again: files that are already complete are not downloaded again.
"""
import argparse

from wildfire.aoi import build_aoi
from wildfire.config import load_config
from wildfire.download import download_ancillary, download_monthly, download_reference
from wildfire.gee import init_ee
from wildfire.gee_data import to_ee_geometry

STEPS = ["aoi", "reference", "ancillary", "monthly", "soil"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="+", choices=STEPS, default=STEPS)
    args = parser.parse_args()

    cfg = load_config()
    burn, prev, study, grid = build_aoi(cfg)
    print(f"EMS burnt area: {burn.union_all().area / 1e4:,.0f} ha | grid {grid.width} x {grid.height} px at {grid.res} m")
    if args.only == ["aoi"]:
        return

    init_ee(high_volume=cfg["download"]["high_volume"])
    region = to_ee_geometry(study, grid.crs)          # study area (perimeter + buffer)
    burn_region = to_ee_geometry(burn.union_all(), grid.crs)

    if "reference" in args.only:
        print("Pre/post reflectance composites:", download_reference(cfg, grid, region))
    if "ancillary" in args.only:
        print("Ancillary data:", download_ancillary(cfg, grid, region, burn_region))
    if "monthly" in args.only:
        log = download_monthly(cfg, grid, region)
        print(f"Months downloaded: {(log['n_scenes'] > 0).sum()} of {len(log)} (details in {cfg['paths']['monthly'] / 'inventory.csv'})")
    if "soil" in args.only:
        log = download_monthly(cfg, grid, region, product="soil")
        print(f"Bare-soil months downloaded: {(log['n_scenes'] > 0).sum()} of {len(log)}")


if __name__ == "__main__":
    main()
