"""Copernicus EMS perimeter and common analysis grid."""
import io
import json
import zipfile
from dataclasses import dataclass, asdict

import geopandas as gpd
import numpy as np

SHP_EXT = (".shp", ".shx", ".dbf", ".prj", ".cpg")


def extract_ems_layers(zip_path, product, out_dir):
    """Extract the shapefiles of the requested EMS product from the nested zip (zip of zips)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    shp = []
    with zipfile.ZipFile(zip_path) as outer:
        inner_names = [n for n in outer.namelist() if n.endswith(".zip") and product in n]
        if not inner_names:
            raise FileNotFoundError(f"Product {product} not found in {zip_path}")
        for name in inner_names:
            with zipfile.ZipFile(io.BytesIO(outer.read(name))) as inner:
                for member in inner.namelist():
                    if member.lower().endswith(SHP_EXT):
                        target = out_dir / member.split("/")[-1]
                        target.write_bytes(inner.read(member))
                        if target.suffix.lower() == ".shp":
                            shp.append(target)
    return sorted(shp)


def load_perimeter(cfg):
    """Return (burnt area, previous event) as GeoDataFrames in the working CRS."""
    ems = cfg["ems"]
    shp = extract_ems_layers(ems["zip"], ems["product"], cfg["paths"]["raw"] / f"{ems['product']}_shp")
    pick = lambda layer: next(p for p in shp if p.stem.split("_")[-2] == layer)
    burn = gpd.read_file(pick(ems["burn_layer"]))
    burn = burn[burn["notation"] == ems["burn_notation"]].to_crs(cfg["grid"]["crs"])
    try:
        prev = gpd.read_file(pick(ems["previous_layer"])).to_crs(cfg["grid"]["crs"])
    except StopIteration:
        prev = burn.iloc[:0]
    return burn, prev


@dataclass
class Grid:
    """Regular grid at `res` m, aligned to multiples of `res` (same pixels for every dataset)."""
    crs: str
    res: float
    x0: float      # west edge
    y0: float      # north edge
    width: int
    height: int

    @classmethod
    def from_bounds(cls, bounds, crs, res):
        minx, miny, maxx, maxy = bounds
        minx, miny = np.floor(minx / res) * res, np.floor(miny / res) * res
        maxx, maxy = np.ceil(maxx / res) * res, np.ceil(maxy / res) * res
        return cls(crs, res, float(minx), float(maxy), int(round((maxx - minx) / res)), int(round((maxy - miny) / res)))

    @property
    def bounds(self):
        return (self.x0, self.y0 - self.height * self.res, self.x0 + self.width * self.res, self.y0)

    @property
    def transform(self):
        from affine import Affine
        return Affine(self.res, 0, self.x0, 0, -self.res, self.y0)

    def tiles(self, size):
        """Blocks (col, row, width, height) used to split the GEE requests."""
        for r in range(0, self.height, size):
            for c in range(0, self.width, size):
                yield c, r, min(size, self.width - c), min(size, self.height - r)

    def ee_grid(self, col=0, row=0, width=None, height=None):
        """'grid' dictionary for ee.data.computePixels, for one block of the grid."""
        return {
            "dimensions": {"width": width or self.width, "height": height or self.height},
            "affineTransform": {"scaleX": self.res, "shearX": 0, "translateX": self.x0 + col * self.res,
                                "shearY": 0, "scaleY": -self.res, "translateY": self.y0 - row * self.res},
            "crsCode": self.crs,
        }

    def save(self, path):
        path.write_text(json.dumps(asdict(self), indent=1))

    @classmethod
    def load(cls, path):
        return cls(**json.loads(path.read_text()))


def build_aoi(cfg):
    """Perimeter, study area (perimeter + buffer) and grid; everything is saved in data/processed."""
    burn, prev = load_perimeter(cfg)
    union = burn.union_all()
    study = union.buffer(cfg["grid"]["buffer_m"])
    grid = Grid.from_bounds(study.bounds, cfg["grid"]["crs"], cfg["grid"]["res"])

    out = cfg["paths"]["processed"]
    burn.to_file(out / "ems_perimeter.gpkg", layer="burnt_area", driver="GPKG")
    if len(prev):
        prev.to_file(out / "ems_perimeter.gpkg", layer="previous_event", driver="GPKG")
    gpd.GeoSeries([study], crs=grid.crs).to_file(out / "ems_perimeter.gpkg", layer="study_area", driver="GPKG")
    grid.save(out / "grid.json")
    return burn, prev, study, grid
