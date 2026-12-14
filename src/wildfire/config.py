"""Reads config.yaml and resolves the project paths."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load_config(path=None):
    path = Path(path) if path else ROOT / "config.yaml"
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    # Relative paths refer to the project root, whatever folder the code is launched from
    cfg["paths"] = {k: ROOT / v for k, v in cfg["paths"].items()}
    cfg["ems"]["zip"] = ROOT / cfg["ems"]["zip"]
    for p in cfg["paths"].values():
        p.mkdir(parents=True, exist_ok=True)
    return cfg
