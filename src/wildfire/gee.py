"""Google Earth Engine authentication and initialisation."""
import os

import ee
from dotenv import load_dotenv

from .config import ROOT

HIGH_VOLUME_URL = "https://earthengine-highvolume.googleapis.com"


def init_ee(project=None, high_volume=True):
    """Initialise Earth Engine with the Google Cloud project set in .env (GEE_PROJECT).

    The first time it opens the browser for the login (ee.Authenticate); the credentials are stored
    on the computer, so later runs do not need it.
    """
    load_dotenv(ROOT / ".env", override=True)   # .env wins over variables already set (even empty) in the kernel
    project = project or os.environ.get("GEE_PROJECT")
    if not project or project in ("your-gee-project", "il-tuo-progetto-gee"):
        raise RuntimeError("Set GEE_PROJECT in the .env file (see .env.example and the README).")
    url = HIGH_VOLUME_URL if high_volume else None
    try:
        ee.Initialize(project=project, opt_url=url)
    except Exception:
        ee.Authenticate()
        ee.Initialize(project=project, opt_url=url)
    print(f"Earth Engine initialised (project: {project}{', high-volume endpoint' if high_volume else ''})")
