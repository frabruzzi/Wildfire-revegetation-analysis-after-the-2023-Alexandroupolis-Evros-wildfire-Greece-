"""Burn severity from pre/post NBR: dNBR corrected with the control area, RdNBR, RBR, USGS classes."""
import numpy as np
import pandas as pd
import xarray as xr

# USGS classes (Key & Benson 2006) applied to dNBR (not multiplied by 1000)
SEV_BINS = [-0.1, 0.1, 0.27, 0.44, 0.66]
SEV_LABELS = ["Enhanced regrowth", "Unburned", "Low", "Moderate-low", "Moderate-high", "High"]
SEV_RANGES = ["< −0.10", "−0.10 – 0.10", "0.10 – 0.27", "0.27 – 0.44", "0.44 – 0.66", "> 0.66"]
SEV_COLORS = ["#1a9850", "#d9ef8b", "#fee08b", "#fdae61", "#f46d43", "#a50026"]
BURNED_CLASSES = [2, 3, 4, 5]


def control_mask(masks, ndvi_pre, veg_group, natural_groups, ndvi_min=0.3):
    """Control pixels: ring outside the perimeter, natural vegetation (CORINE), vegetated before the fire."""
    return masks.ring & veg_group.isin(natural_groups) & (ndvi_pre > ndvi_min)


def compute_severity(nbr_pre, nbr_post, control):
    """dNBR corrected with the control median (Parks et al. 2014), RdNBR (Miller & Thode 2007), RBR, classes."""
    dnbr = nbr_pre - nbr_post
    offset = float(dnbr.where(control).median())
    dnbr_c = dnbr - offset
    rdnbr = dnbr_c / np.sqrt(np.abs(nbr_pre).clip(min=0.001))
    rbr = dnbr_c / (nbr_pre + 1.001)
    sev = xr.apply_ufunc(np.digitize, dnbr_c, kwargs={"bins": SEV_BINS}).where(dnbr_c.notnull())
    out = xr.Dataset({"dnbr": dnbr, "dnbr_c": dnbr_c, "rdnbr": rdnbr, "rbr": rbr, "severity": sev})
    out.attrs["dnbr_offset"] = offset
    return out


def area_table(severity, mask, pix_ha):
    vals = severity.where(mask).values
    vals = vals[~np.isnan(vals)].astype(int)
    tab = pd.DataFrame({"Class": SEV_LABELS, "dNBR": SEV_RANGES,
                        "Hectares": np.bincount(vals, minlength=len(SEV_LABELS)) * pix_ha})
    tab["% area"] = 100 * tab["Hectares"] / tab["Hectares"].sum()
    return tab


def severity_by_group(severity, mask, groups, pix_ha):
    """Hectares per (vegetation group, severity class) inside `mask`."""
    m = mask.values & ~np.isnan(severity.values)
    df = pd.DataFrame({"group": groups.values[m], "class": severity.values[m].astype(int)})
    tab = df.groupby(["group", "class"]).size().unstack(fill_value=0) * pix_ha
    return tab.rename(columns=dict(enumerate(SEV_LABELS)))
