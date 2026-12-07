"""
rodpump_model.py
Calculation engine of the Rod-Pump Performance Predictor (PNGE5112, Group 1).

Three tools, one per analysis in the report:
  1. solve()            Physics model of one rod-pumped well (calibrated on well SWO)
  2. diagnose_fillage() Pump-fillage screening of a well from SPM and fillage (NK field method)
  3. predict_from_settings()  Rate estimate from plunger, stroke and speed (published-wells models)

Oilfield units: psi, ft, in, SPM, bbl/d, lb, in-lb.
No package beyond NumPy is needed for this file.
"""
from __future__ import annotations
import math
import numpy as np

# ---------------------------------------------------------------- constants
E_STEEL = 30.0e6          # psi, Young's modulus of steel rods
ROD_TABLE = {             # rod size (in): (area in2, weight lb/ft in air)
    0.625: (0.307, 1.164),
    0.750: (0.442, 1.634),
    0.875: (0.601, 2.224),
    1.000: (0.785, 2.904),
}
SURFACE_EFF = 0.745       # motor + gearbox + belts; gives 39% system efficiency at SWO
MIN_SUBMERGENCE_FT = 50.0 # minimum liquid above the pump before the well pumps off

# Default case: well SWO, Pertamina EP Cepu (Oraplawal et al., 2025)
SWO = dict(
    Pr=536.5, J=0.86, D_perf=2158.9, D_pump=1689.72, wc=0.91, SG_oil=0.839, SG_water=1.0,
    Pc=20.0, Pthp=100.0, S=74.0, N=11.0, Dp=1.75, rod=0.875,
    gearbox=320000.0, structure=24600.0, pump_eff=0.623, slip_coef=0.002067,
)

# ---------------------------------------------------------------- basic equations
def displacement(S: float, N: float, Dp: float) -> float:
    """Theoretical pump displacement, bbl/d (Equation 1): PD = 0.1166 S N D^2."""
    return 0.1166 * S * N * Dp ** 2


def fluid_gradient(wc: float, SG_oil: float, SG_water: float = 1.0) -> float:
    """Gradient of the produced liquid, psi/ft."""
    return 0.433 * (wc * SG_water + (1.0 - wc) * SG_oil)


def _pump(p: dict, pip: float) -> dict:
    """Pump side at a given pump intake pressure (psi)."""
    g = fluid_gradient(p["wc"], p["SG_oil"], p["SG_water"])
    G = g / 0.433
    L = p["D_pump"]
    Ap = math.pi / 4 * p["Dp"] ** 2
    Ar, wr = ROD_TABLE[p["rod"]]
    Wr = wr * L                                      # rod weight in air, lb
    alpha = p["S"] * p["N"] ** 2 / 70500.0           # Mills acceleration factor (Eq. 5)
    h_above = max((pip - p["Pc"]) / g, 0.0)          # liquid above the pump, ft
    dP = p["Pthp"] + g * (L - h_above)               # net pressure on the plunger, psi
    Fo = dP * Ap                                     # fluid load, lb
    e_rod = Fo * L * 12.0 / (E_STEEL * Ar)           # rod stretch, in
    e_over = 40.8 * L ** 2 * alpha / E_STEEL         # Coberly overtravel, in
    Sp = p["S"] + e_over - e_rod                     # effective plunger stroke (Eq. 2), tubing anchored
    q_cap = 0.1166 * Sp * p["N"] * p["Dp"] ** 2 * p["pump_eff"] - p["slip_coef"] * dP
    return dict(g=g, G=G, Ap=Ap, Wr=Wr, alpha=alpha, h_above=h_above, dP=dP, Fo=Fo,
                e_rod=e_rod, e_over=e_over, Sp=Sp, q_cap=max(q_cap, 0.0))


def solve(**kw) -> dict:
    """Operating point of the well: pump rate = reservoir inflow.

    Any input not given takes the SWO value. Returns rates, pressures, fillage,
    loads, torque, energy and the limiting side ('Pump' or 'Reservoir').
    """
    p = {**SWO, **kw}
    g = fluid_gradient(p["wc"], p["SG_oil"], p["SG_water"])
    dz = p["D_perf"] - p["D_pump"]
    pwf_of = lambda pip: pip + g * dz
    inflow = lambda pip: max(p["J"] * (p["Pr"] - pwf_of(pip)), 0.0)

    pip_min = p["Pc"] + g * MIN_SUBMERGENCE_FT
    pump_min = _pump(p, pip_min)
    if pump_min["q_cap"] >= inflow(pip_min):          # pump can out-lift the reservoir: pumped off
        pip = pip_min
        q = inflow(pip)
        fill = q / pump_min["q_cap"] if pump_min["q_cap"] > 0 else 0.0
        limit = "Reservoir"
        pm = pump_min
    else:                                             # bisection on intake pressure
        lo, hi = pip_min, p["Pr"] - g * dz
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if _pump(p, mid)["q_cap"] > inflow(mid):
                hi = mid
            else:
                lo = mid
        pip = 0.5 * (lo + hi)
        pm = _pump(p, pip)
        q = inflow(pip)
        fill = 1.0
        limit = "Pump"

    # loads (Eq. 6) and torque, using the fluid load actually lifted
    Fo_eff = pm["Fo"] * fill
    buoy = pm["Wr"] * (1 - 0.128 * pm["G"])
    PPRL = Fo_eff + buoy + pm["Wr"] * pm["alpha"]
    MPRL = buoy - pm["Wr"] * pm["alpha"]
    PT = (PPRL - 0.95 * MPRL) * p["S"] / 2.0
    # energy
    net_lift = p["D_pump"] - pm["h_above"] + p["Pthp"] / g
    hhp = 7.36e-6 * q * pm["G"] * net_lift
    fhp = 6.31e-7 * pm["Wr"] * p["S"] * p["N"]
    motor_hp = (hhp + fhp) / SURFACE_EFF
    kwh_bbl = motor_hp * 0.7457 * 24 / q if q > 0 else float("nan")
    pwf = pwf_of(pip)
    q_limit = inflow(pip_min)
    return dict(
        q_liquid=q, q_oil=q * (1 - p["wc"]), q_water=q * p["wc"], fillage=fill, limited_by=limit,
        PD=displacement(p["S"], p["N"], p["Dp"]), Sp=pm["Sp"], Ev=q / displacement(p["S"], p["N"], p["Dp"]),
        pwf=pwf, pip=pip, fluid_above_pump_ft=pm["h_above"], q_limit=q_limit,
        PPRL=PPRL, MPRL=MPRL, PT=PT, gearbox_load=PT / p["gearbox"], structure_load=PPRL / p["structure"],
        hydraulic_hp=hhp, motor_hp=motor_hp, kwh_per_bbl=kwh_bbl, system_eff=hhp / motor_hp,
        inputs=p,
    )


def speed_sweep(spm=np.arange(4.0, 16.01, 0.1), **kw) -> list[dict]:
    """Solve the well for a range of pumping speeds."""
    return [dict(SPM=float(n), **{k: v for k, v in solve(**{**kw, "N": float(n)}).items() if k != "inputs"}) for n in spm]


def best_speed(target_fill=0.85, spm=np.arange(4.0, 16.01, 0.1), **kw) -> dict:
    """Highest liquid rate with fillage >= target; ties go to the lowest speed."""
    rows = [r for r in speed_sweep(spm, **kw) if r["fillage"] >= target_fill - 1e-9]
    if not rows:
        return {}
    qmax = max(r["q_liquid"] for r in rows)
    return min((r for r in rows if r["q_liquid"] >= qmax * 0.9995), key=lambda r: r["SPM"])


def inflow_curve(Pr: float, J: float, n: int = 50) -> tuple[np.ndarray, np.ndarray]:
    """Straight-line IPR (Equation 4): pwf from Pr to 0 and the matching rate."""
    pwf = np.linspace(Pr, 0, n)
    return J * (Pr - pwf), pwf


TORNADO = [  # (label, input key, low, high)
    ("Plunger diameter, in", "Dp", 1.50, 2.00),
    ("Pumping speed, SPM", "N", 9.0, 13.0),
    ("Stroke length, in", "S", 64.0, 86.0),
    ("Pump efficiency (leaks, fill)", "pump_eff", 0.53, 0.72),
    ("Reservoir pressure, psi", "Pr", 456.0, 617.0),
    ("Pump setting depth, ft", "D_pump", 1520.0, 1860.0),
    ("Productivity index, bbl/d/psi", "J", 0.73, 0.99),
    ("Water cut, fraction", "wc", 0.85, 0.95),
]


def sensitivity(base: dict | None = None, items=TORNADO) -> list[dict]:
    """One-at-a-time sensitivity of the liquid rate (tornado chart data)."""
    base = base or {}
    q0 = solve(**base)["q_liquid"]
    out = []
    for label, key, lo, hi in items:
        ql = solve(**{**base, key: lo})["q_liquid"] - q0
        qh = solve(**{**base, key: hi})["q_liquid"] - q0
        out.append(dict(parameter=label, low=lo, high=hi, change_low=ql, change_high=qh, swing=abs(qh - ql)))
    return sorted(out, key=lambda r: -r["swing"])


# ---------------------------------------------------------------- tool 2: fillage screening
def diagnose_fillage(spm: float, fillage_pct: float) -> dict:
    """Screen a well from its pumping speed and pump fillage (Section 8.6 rule)."""
    filled = spm * fillage_pct / 100.0                 # production index (Eq. 7)
    wasted = 1.0 - fillage_pct / 100.0                 # share of strokes lifting no liquid
    spm85 = filled / 0.85                              # first estimate (Eq. 9)
    if fillage_pct >= 85:
        status, action = "Pump-limited", "Speed can rise in small steps while fillage stays above 85%; confirm submergence with a fluid-level survey."
    elif fillage_pct >= 65:
        status, action = "Near the limit", "Hold the speed and re-check monthly; inflow may be declining."
    else:
        status, action = "Reservoir-limited (over-pumped)", f"After ruling out gas and leakage, lower the speed in steps of about 1 SPM towards {spm85:.1f} SPM and watch fillage."
    return dict(filled_strokes_per_min=filled, wasted_strokes=wasted, spm_for_85=spm85, status=status, action=action)


def summarise_hourly(df):
    """Per-well summary of hourly data (pandas DataFrame with well_id, SPM, pump_fillage_pct).
    Applies the running filter (SPM > 0.5 and fillage recorded)."""
    import pandas as pd
    d = df[(df["SPM"] > 0.5) & df["pump_fillage_pct"].notna()].copy()
    d["filled"] = d["SPM"] * d["pump_fillage_pct"] / 100.0
    rows = []
    for w, g in d.groupby("well_id"):
        slope = np.polyfit(g["SPM"], g["pump_fillage_pct"], 1)[0] if g["SPM"].nunique() > 1 else float("nan")
        corr = g["SPM"].corr(g["pump_fillage_pct"]) if g["SPM"].nunique() > 1 else float("nan")
        mean_fill = g["pump_fillage_pct"].mean()
        dg = diagnose_fillage(g["SPM"].mean(), mean_fill)
        rows.append(dict(well=w, hours=len(g), mean_SPM=g["SPM"].mean(), mean_fillage=mean_fill,
                         filled_strokes_per_min=g["filled"].mean(),
                         wasted_strokes=1 - g["filled"].sum() / g["SPM"].sum(),
                         corr_SPM_fillage=corr, fillage_change_per_SPM=slope,
                         spm_for_85=g["filled"].mean() / 0.85, status=dg["status"]))
    return pd.DataFrame(rows)


# NK field summary from the report (Table 4 and Table 9)
NK_WELLS = [
    ("NK-7", 4.45, 33.1), ("NK-68", 4.83, 70.0), ("NK-77", 5.56, 69.1), ("NK-82", 6.24, 14.7),
    ("NK-86", 6.89, 20.3), ("NK-91", 5.98, 85.4), ("NK-93", 5.02, 19.7),
]

# ---------------------------------------------------------------- tool 3: rate from settings
# Log-linear fit on the 14 published wells with known plunger size (Equation 10, Table 13)
B0, B_D, B_S, B_N = -4.07437, 0.763669, 1.371459, 1.283987
MEDIAN_EV = 0.673   # median volumetric efficiency of the 15 published wells

PUBLISHED_WELLS = [  # name, plunger in, stroke in, SPM, measured q bbl/d
    ("SWO", 1.75, 74, 11, 176.13), ("A-1", 1.75, 67, 12.75, 235), ("A-2", 1.75, 74, 13.2, 264),
    ("Z-1", 2.0, 85, 9.51, 294), ("Z-2", 2.0, 102, 8.71, 327), ("AH-052", 2.25, 120, 5, 264),
    ("X", 2.25, 54, 7, 90), ("Sumur-Z", 2.25, 100, 6, 156), ("Sumur-F", 2.25, 120, 5, 104),
    ("Sumur-M", 2.25, 120, 4, 168), ("EP", 2.25, 168, 10, 667.6), ("Field well 1", 2.25, 123, 6.91, 176),
    ("Field well 2", 2.25, 168, 5.54, 398), ("HPU well", 1.5, 120, 5, 120),
]


def predict_from_settings(Dp: float, S: float, N: float, q_measured: float | None = None) -> dict:
    """Estimate the rate of any rod-pumped well from its three settings."""
    pd_ = displacement(S, N, Dp)
    q_reg = math.exp(B0 + B_D * math.log(Dp) + B_S * math.log(S) + B_N * math.log(N))
    out = dict(PD=pd_, q_median_eff=MEDIAN_EV * pd_, q_regression=q_reg)
    if q_measured:
        ev = q_measured / pd_
        out.update(Ev=ev, below_70=ev < 0.70,
                   note="Efficiency below 70%: check with a dynamometer card for leakage, gas or over-displacement."
                   if ev < 0.70 else "Efficiency at or above the 70% reference.")
    return out


if __name__ == "__main__":
    r = solve()
    print(f"SWO base: q={r['q_liquid']:.1f} bbl/d, pwf={r['pwf']:.1f} psi, Sp={r['Sp']:.2f} in, "
          f"PD={r['PD']:.1f}, PPRL={r['PPRL']:.0f}, MPRL={r['MPRL']:.0f}, PT={r['PT']:.0f}, "
          f"kWh/bbl={r['kwh_per_bbl']:.3f}, sys eff={r['system_eff']:.2f}, q_limit={r['q_limit']:.1f}")
