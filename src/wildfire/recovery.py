"""Recovery time series per stratum (severity × vegetation), corrected for seasonality and with the control.

Definitions (for each stratum s, index X, month t with calendar month m):
    X_s(t)      median of the stratum pixels in the monthly composite
    C_s(m)      pre-fire climatology: median of X_s over the months m of the pre-fire period
    A_s(t)      anomaly = X_s(t) - C_s(m)
    R_s(t)      control-corrected residual deficit = -(A_s(t) - A_ctrl(t))
                (for X = NBR it is the "residual dNBR": about the initial dNBR in September 2023, 0 at full recovery)
    P_s(t)      % recovered = 100 * (1 - R_s(t) / R_s(t0)), t0 = first month after the fire
"""
import numpy as np
import pandas as pd
import rasterio

from .io import NATURAL_GROUPS
from .severity import SEV_LABELS

NODATA = -32768


def monthly_files(cfg, folder="monthly"):
    """{month: path} of the monthly composites in a folder (paths.monthly or paths.monthly_soil)."""
    d = cfg["paths"][folder]
    inv = pd.read_csv(d / "inventory.csv", parse_dates=["month"])
    inv = inv[inv["n_scenes"] > 0]
    return {m: d / f for m, f in zip(inv["month"], inv["file"])}


def build_labels(sev_ds, veg, include_groups=NATURAL_GROUPS, burned_classes=(2, 3, 4, 5)):
    """Stratum labels for the analysed pixels.

    Returns a dict {set_name: (linear_indices, labels)} with three sets:
      - 'group':   "<vegetation> | <severity>" for the burnt pixels of natural vegetation
      - 'all':     "All | <severity>" (natural vegetation pooled)
      - 'control': "Control | <vegetation>" and "Control | All"
    """
    sev = sev_ds["severity"].values.ravel()
    burn = sev_ds["burn"].values.ravel() == 1
    ctrl = sev_ds["control"].values.ravel() == 1
    g = veg.values.ravel()
    natural = np.isin(g, include_groups)
    burned = burn & natural & np.isin(sev, burned_classes)
    idx_b = np.flatnonzero(burned)
    sev_lab = np.array(SEV_LABELS, dtype=object)[sev[idx_b].astype(int)]
    idx_c = np.flatnonzero(ctrl & natural)
    return {
        "group": (idx_b, g[idx_b].astype(object) + " | " + sev_lab),
        "all": (idx_b, "All | " + sev_lab),
        "control": (np.concatenate([idx_c, idx_c]),
                    np.concatenate(["Control | " + g[idx_c].astype(object),
                                    np.full(idx_c.size, "Control | All", dtype=object)])),
    }


def strata_monthly(cfg, labels, indices=("nbr", "ndvi", "ndmi"), cache=None, folder="monthly", stat="median"):
    """Monthly median and fraction of valid pixels for each stratum and index (long table).

    stat="median" (indices) or "mean" (fractions: the stratum mean is the fraction of the surface).
    One month is read at a time, so memory stays low even with 95 months. The result can be saved
    to `cache` (CSV) and read back in later runs. A cache whose strata or indices differ from the
    requested ones (e.g. written with older labels) is ignored and rebuilt.
    """
    if cache is not None and cache.exists():
        cached = pd.read_csv(cache, parse_dates=["month"])
        wanted = set().union(*(set(pd.unique(lab)) for _, lab in labels.values()))
        if set(cached["stratum"]) == wanted and set(cached["index"]) == set(indices):
            return cached
        print(f"{cache.name}: strata or indices differ from the requested ones, recomputing")
    scale = cfg["sentinel2"]["scale_factor"]
    rows = []
    files = monthly_files(cfg, folder)
    # Labels are converted once to integer codes: grouping by numbers is much faster than by strings
    prepared = []
    for idx, lab in labels.values():
        codes, cats = pd.factorize(lab)
        prepared.append((codes, list(cats), np.bincount(codes), idx))
    try:
        from tqdm.auto import tqdm
        it = tqdm(files.items(), desc="Months")
    except ImportError:
        it = files.items()
    for month, path in it:
        with rasterio.open(path) as src:
            desc = list(src.descriptions)
            bands = {ix: src.read(desc.index(ix) + 1).ravel() for ix in indices}
        for codes, cats, n_tot, idx in prepared:
            for ix in indices:
                v = bands[ix][idx]
                ok = v != NODATA
                med = pd.Series(v[ok] / scale).groupby(codes[ok]).agg(stat).reindex(range(len(cats)))
                n_ok = np.bincount(codes[ok], minlength=len(cats))
                for k, s in enumerate(cats):
                    rows.append((month, ix, s, med.iloc[k], n_ok[k] / n_tot[k], n_tot[k]))
    df = pd.DataFrame(rows, columns=["month", "index", "stratum", "value", "valid_frac", "n_pixels"])
    if cache is not None:
        df.to_csv(cache, index=False)
    return df


def deficit(df, fire_start, min_valid=0.8, interp_limit=3):
    """Add the seasonal anomaly, the control-corrected residual deficit (R) and the % recovered (P).

    Months with a valid fraction < min_valid become missing; internal gaps of up to `interp_limit`
    months are linearly interpolated (as in the snow lab).
    """
    fire_start = pd.Timestamp(fire_start)
    first_post = (fire_start + pd.offsets.MonthBegin(1)).normalize()
    wide = df.pivot_table(index="month", columns=["index", "stratum"], values="value")
    valid = df.pivot_table(index="month", columns=["index", "stratum"], values="valid_frac")
    full_idx = pd.date_range(wide.index.min(), wide.index.max(), freq="MS")
    wide = wide.where(valid >= min_valid).reindex(full_idx)
    wide = wide.interpolate(limit=interp_limit, limit_area="inside")

    pre = wide[wide.index < fire_start.replace(day=1)]
    clim = pre.groupby(pre.index.month).median()
    anom = wide - clim.reindex(wide.index.month).set_axis(wide.index)

    out = []
    for (ix, s) in wide.columns:
        if s.startswith("Control"):
            continue
        group = s.split(" | ")[0]
        ctrl = f"Control | {group}"
        if (ix, ctrl) not in anom:
            ctrl = "Control | All"
        R = -(anom[(ix, s)] - anom[(ix, ctrl)])
        r0 = R.loc[first_post] if first_post in R.index else np.nan
        part = pd.DataFrame({"month": wide.index, "index": ix, "stratum": s, "value": wide[(ix, s)].values,
                             "anomaly": anom[(ix, s)].values, "ctrl_anomaly": anom[(ix, ctrl)].values,
                             "R": R.values, "P": 100 * (1 - R.values / r0) if r0 and r0 > 0 else np.nan})
        out.append(part)
    res = pd.concat(out, ignore_index=True)
    res[["group", "severity"]] = res["stratum"].str.split(" \\| ", expand=True)
    return res, anom


def recovery_trends(res, fire_start, index="nbr", target_pct=80):
    """Post-fire trend of the deficit R for each stratum (not used in the notebooks: see fit_asymptotic).

    - linear: R(t) = a + b t, time to target = when R falls to (1 - target) * R0;
    - exponential: R(t) = R0 exp(-t / tau), fitted with a regression on log(R) (R > 0 only);
      time to target = tau * ln(1 / (1 - target)).
    t in years from the first month after the fire; the regressions use the monthly values.
    """
    first_post = (pd.Timestamp(fire_start) + pd.offsets.MonthBegin(1)).normalize()
    rows = []
    for s, g in res[(res["index"] == index) & (res.month >= first_post)].groupby("stratum"):
        g = g.dropna(subset=["R"])
        if len(g) < 12:
            continue
        t = (g.month - first_post).dt.days.values / 365.25
        R = g.R.values
        R0 = R[0]
        b, a = np.polyfit(t, R, 1)
        frac = 1 - target_pct / 100
        t_lin = (frac * R0 - a) / b if b < 0 else np.inf
        pos = R > 0.005
        if pos.sum() >= 12:
            slope, icpt = np.polyfit(t[pos], np.log(R[pos]), 1)
            tau = -1 / slope if slope < 0 else np.inf
        else:
            tau, icpt = np.nan, np.nan
        last12 = g[g.month > g.month.max() - pd.DateOffset(months=12)]
        rows.append(dict(stratum=s, R0=R0, R_last12m=last12.R.mean(), P_last12m=last12.P.mean(),
                         lin_slope_per_year=b, years_to_target_lin=t_lin,
                         tau_years=tau, years_to_target_exp=tau * np.log(1 / frac) if np.isfinite(tau) else np.inf))
    out = pd.DataFrame(rows).set_index("stratum")
    return out


def hydro_year_precip(era5, clim_years=(1991, 2020)):
    """Precipitation per hydrological year (October–September) and anomaly with respect to the climatology."""
    p = era5["precip_mm"].copy()
    hy = p.index.year + (p.index.month >= 10)
    counts = p.groupby(hy).count()
    annual = p.groupby(hy).sum()[counts == 12]
    clim = annual.loc[clim_years[0]:clim_years[1]]
    return pd.DataFrame({"P_mm": annual, "anomaly_%": 100 * (annual / clim.mean() - 1),
                         "z": (annual - clim.mean()) / clim.std()})


def spi_like(era5, window=12, clim_years=(1991, 2020)):
    """Standardised anomaly of the rainfall accumulated over `window` months (simplified SPI-like index)."""
    p = era5["precip_mm"].rolling(window).sum()
    ref = p[(p.index.year >= clim_years[0]) & (p.index.year <= clim_years[1])]
    mu = ref.groupby(ref.index.month).mean()
    sd = ref.groupby(ref.index.month).std()
    return (p - mu.reindex(p.index.month).values) / sd.reindex(p.index.month).values


def _read_index(path, index, scale):
    with rasterio.open(path) as src:
        a = src.read(list(src.descriptions).index(index) + 1).astype("float32")
    a[a == NODATA] = np.nan
    return a / scale


def pixel_anomaly(cfg, months, index, control, folder="monthly", pre_years=(2019, 2020, 2021, 2022)):
    """Control-corrected anomaly per pixel, averaged over `months`.

    For each month: (value − pre-fire climatology of the same calendar month, per-pixel median over `pre_years`)
    − median anomaly of the control. Returns the mean over the requested months.
    """
    files = monthly_files(cfg, folder)
    scale = cfg["sentinel2"]["scale_factor"]
    control = np.asarray(control, bool)
    out = []
    for month in pd.to_datetime(list(months)):
        pre = [files[m] for m in files if m.month == month.month and m.year in pre_years]
        if not pre or month not in files:
            raise ValueError(f"Missing composites needed for {month:%Y-%m}")
        with np.errstate(all="ignore"):
            clim = np.nanmedian(np.stack([_read_index(p, index, scale) for p in pre]), axis=0)
            anom = _read_index(files[month], index, scale) - clim
        out.append(anom - np.nanmedian(anom[control]))
    with np.errstate(all="ignore"):
        return np.nanmean(np.stack(out), axis=0)


def pixel_deficit(cfg, month, index, control, pre_years=(2019, 2020, 2021, 2022)):
    """Residual deficit per pixel in one month: −(control-corrected anomaly). For NBR it is the residual dNBR."""
    return -pixel_anomaly(cfg, [month], index, control, pre_years=pre_years)


def fit_asymptotic(res, fire_start, index="nbr", tau_grid=None, seasonal=True):
    """Recovery model with an asymptote and an annual cycle for each stratum:

        R(t) = R_inf + (R0 − R_inf) · exp(−t / tau) + a · cos(2πt) + b · sin(2πt)

    - tau: characteristic time of the fast phase (years); t_half = tau · ln 2 is the time needed to halve
      the distance from the plateau;
    - R_inf: plateau deficit (annual mean, without the seasonal cycle), the part not recovered in the
      fast phase (for NBR: missing canopy);
    - R0: deseasonalised deficit at t = 0 (first month after the fire); R0_obs is the observed value;
    - P_inf: % recovered at the plateau = 100 · (1 − R_inf / R0);
    - R_last12, P_last12: observed mean deficit over the last 12 months and the matching % recovered
      (no extrapolation: the reference against which the projected plateau should be read). P_last12 is
      divided by the deseasonalised R0, not by R0_obs, so neither term carries a seasonal phase;
    - plateau_ok: False if tau falls on the edge of the grid or R_inf is outside [0, R0]: the decline is
      still close to linear and three years of data cannot locate a plateau;
    - season_amp = sqrt(a² + b²): half the spring–summer swing of the deficit. After the fire the deficit
      is low in spring and high in late summer; without this term the seasonal swing, sampled unevenly
      at the ends of the series, would bias R_inf and tau.
    t is in years from the first month after the fire, so cos/sin(2πt) describe a 12-month cycle.
    For a fixed tau the model is linear in its coefficients: they are fitted by least squares and the
    tau with the smallest error on a grid is chosen (no scipy needed). The returned curves are
    (months, trend without seasonal cycle, full model).
    """
    tau_grid = np.geomspace(0.05, 10, 300) if tau_grid is None else tau_grid
    first_post = (pd.Timestamp(fire_start) + pd.offsets.MonthBegin(1)).normalize()
    rows, curves = [], {}
    for st, g in res[(res["index"] == index) & (res.month >= first_post)].groupby("stratum"):
        g = g.dropna(subset=["R"])
        if len(g) < 12:
            continue
        t = (g.month - first_post).dt.days.values / 365.25
        R = g.R.values
        season = np.column_stack([np.cos(2 * np.pi * t), np.sin(2 * np.pi * t)]) if seasonal else np.empty((len(t), 0))
        best = None
        for tau in tau_grid:
            X = np.column_stack([np.ones_like(t), np.exp(-t / tau), season])
            coef, *_ = np.linalg.lstsq(X, R, rcond=None)
            sse = ((R - X @ coef) ** 2).sum()
            if best is None or sse < best[0]:
                best = (sse, tau, coef, X)
        sse, tau, coef, X = best
        r_inf, amp = coef[:2]
        r0 = r_inf + amp
        r2 = 1 - sse / ((R - R.mean()) ** 2).sum()
        at_limit = bool(np.isclose(tau, tau_grid[[0, -1]]).any())
        r_last12 = R[-12:].mean()          # a full annual cycle: observed level without the seasonal swing
        rows.append(dict(stratum=st, R0=r0, R0_obs=R[0] if g.month.iloc[0] == first_post else np.nan,
                         R_last12=r_last12, P_last12=100 * (1 - r_last12 / r0) if r0 > 0 else np.nan,
                         R_inf=r_inf, P_inf=100 * (1 - r_inf / r0) if r0 > 0 else np.nan,
                         tau_years=tau, t_half_years=tau * np.log(2),
                         season_amp=float(np.hypot(*coef[2:4])) if seasonal else 0.0, R2_fit=r2,
                         tau_at_limit=at_limit,
                         # plateau identified only if tau is inside the grid and 0 <= R_inf <= R0
                         plateau_ok=bool(not at_limit and 0 <= r_inf <= r0)))
        curves[st] = (g.month.values, r_inf + amp * np.exp(-t / tau), X @ coef)
    return pd.DataFrame(rows).set_index("stratum"), curves
