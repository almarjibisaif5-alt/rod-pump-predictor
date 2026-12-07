"""
Rod-Pump Performance Predictor (PNGE5112, Group 1)
Run with:   streamlit run app.py
"""
import io
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import streamlit as st

import rodpump_model as m

st.set_page_config(page_title="Rod-Pump Performance Predictor", page_icon="🛢️", layout="wide")

TEAL, RED, NAVY, GREY, AMBER = "#1F8A80", "#C8553D", "#14213D", "#5B6B7F", "#E09F3E"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 10,
                     "axes.edgecolor": GREY, "axes.labelcolor": "#1B2433", "xtick.color": GREY, "ytick.color": GREY})

st.sidebar.title("Rod-Pump Predictor")
st.sidebar.caption("PNGE5112 · Group 1 · real field data only")
page = st.sidebar.radio("Choose a tool", ["Home", "1. Well model (predict production)", "2. Fillage screening", "3. Rate from pump settings"])


def csv_button(df: pd.DataFrame, name: str, label: str = "Download results (CSV)"):
    st.download_button(label, df.to_csv(index=False).encode(), file_name=name, mime="text/csv")


# ------------------------------------------------------------------ HOME
if page == "Home":
    st.title("Rod-Pump Performance Predictor")
    st.write("Predict the production of a rod-pumped well under different operating and reservoir "
             "conditions. The platform runs the same Python models as the report.")
    c1, c2, c3 = st.columns(3)
    c1.subheader("1. Well model")
    c1.write("Enter reservoir, well and pump data. Get the liquid and oil rate, pump fillage, "
             "loads, energy, the best pumping speed and a sensitivity chart. Calibrated on well SWO.")
    c2.subheader("2. Fillage screening")
    c2.write("Enter a well's pumping speed and fillage, or upload hourly SCADA data. Get wasted strokes, "
             "whether the well is pump- or reservoir-limited, and the speed for 85% fillage.")
    c3.subheader("3. Rate from settings")
    c3.write("Enter plunger size, stroke and speed of any well. Get the theoretical displacement, an "
             "estimated rate from the 15 published wells and the pump efficiency.")
    st.info("How to use: pick a tool on the left, change the numbers, and read the results. "
            "Every result can be downloaded as a CSV file.")
    st.caption("Models: Equation 1 to 10 of the report. Data: NK field SCADA (7 wells) and 15 published wells.")

# ------------------------------------------------------------------ 1. WELL MODEL
elif page.startswith("1"):
    st.title("Well model: predict production")
    st.caption("Default values are well SWO (Pertamina EP Cepu). Change any input; results update at once.")
    d = m.SWO
    with st.sidebar:
        st.header("Inputs")
        st.subheader("Reservoir")
        Pr = st.number_input("Reservoir pressure, psi", 50.0, 5000.0, d["Pr"], 10.0)
        J = st.number_input("Productivity index, bbl/d/psi", 0.01, 20.0, d["J"], 0.01)
        wc = st.slider("Water cut, fraction", 0.0, 0.99, d["wc"], 0.01)
        SG_oil = st.number_input("Oil specific gravity", 0.70, 1.00, d["SG_oil"], 0.005, format="%.3f")
        st.subheader("Pump settings")
        N = st.slider("Pumping speed, SPM", 2.0, 20.0, d["N"], 0.1)
        S = st.number_input("Stroke length, in", 20.0, 300.0, d["S"], 1.0)
        Dp = st.selectbox("Plunger diameter, in", [1.06, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 2.75], index=3)
        pump_eff = st.slider("Pump efficiency factor", 0.30, 1.00, d["pump_eff"], 0.01,
                             help="Lumps leakage, valve wear and incomplete filling. 0.623 is the SWO calibration.")
        st.subheader("Well")
        D_pump = st.number_input("Pump setting depth, ft", 300.0, 10000.0, d["D_pump"], 10.0)
        D_perf = st.number_input("Mid-perforation depth, ft", 300.0, 12000.0, d["D_perf"], 10.0)
        rod = st.selectbox("Rod size, in", [0.625, 0.75, 0.875, 1.0], index=2)
        Pc = st.number_input("Casing-head pressure, psi", 0.0, 500.0, d["Pc"], 5.0)
        Pthp = st.number_input("Tubing-head pressure, psi", 0.0, 1000.0, d["Pthp"], 5.0)
        gearbox = st.number_input("Gearbox rating, in-lb", 10000.0, 2000000.0, d["gearbox"], 1000.0)
        structure = st.number_input("Structure rating, lb", 1000.0, 50000.0, d["structure"], 100.0)

    if D_perf < D_pump:
        st.error("Mid-perforation depth must be below the pump setting depth.")
        st.stop()

    inp = dict(Pr=Pr, J=J, wc=wc, SG_oil=SG_oil, N=N, S=S, Dp=Dp, pump_eff=pump_eff, D_pump=D_pump,
               D_perf=D_perf, rod=rod, Pc=Pc, Pthp=Pthp, gearbox=gearbox, structure=structure)
    r = m.solve(**inp)

    k = st.columns(5)
    k[0].metric("Liquid rate", f"{r['q_liquid']:.1f} bbl/d")
    k[1].metric("Oil rate", f"{r['q_oil']:.1f} STB/d")
    k[2].metric("Pump fillage", f"{r['fillage']*100:.0f}%")
    k[3].metric("Limited by", r["limited_by"])
    k[4].metric("Reservoir limit", f"{r['q_limit']:.0f} bbl/d")
    k = st.columns(5)
    k[0].metric("Flowing BHP", f"{r['pwf']:.0f} psi")
    k[1].metric("Pump intake pressure", f"{r['pip']:.0f} psi")
    k[2].metric("Gearbox load", f"{r['gearbox_load']*100:.0f}%")
    k[3].metric("Structure load", f"{r['structure_load']*100:.0f}%")
    k[4].metric("Energy", f"{r['kwh_per_bbl']:.2f} kWh/bbl")

    if r["fillage"] < 0.85:
        st.warning("Fillage is below 85%: the well is reservoir-limited at this speed. Lower the speed (see the best speed below).")
    if r["gearbox_load"] > 1 or r["structure_load"] > 1:
        st.error("The pumping unit is overloaded at these settings.")

    best = m.best_speed(**{kk: v for kk, v in inp.items() if kk != "N"})
    if best:
        st.success(f"Best speed (highest rate with fillage of at least 85%): **{best['SPM']:.1f} SPM**, "
                   f"giving {best['q_liquid']:.0f} bbl/d liquid and {best['q_oil']:.1f} STB/d oil.")

    tab1, tab2, tab3, tab4 = st.tabs(["Rate vs speed", "Inflow and pump", "Sensitivity (tornado)", "All results"])
    sweep = pd.DataFrame(m.speed_sweep(np.arange(2.0, 20.01, 0.25), **{kk: v for kk, v in inp.items() if kk != "N"}))
    with tab1:
        fig, ax = plt.subplots(figsize=(8, 3.8))
        ax.plot(sweep["SPM"], sweep["q_liquid"], color=TEAL, lw=2.2, label="Liquid rate")
        ax.axhline(r["q_limit"], color=GREY, ls="--", lw=1, label="Reservoir limit")
        ax.scatter([N], [r["q_liquid"]], color=NAVY, zorder=5, label="Current point")
        ax.set_xlabel("Pumping speed, SPM"); ax.set_ylabel("Liquid rate, bbl/d")
        ax2 = ax.twinx(); ax2.plot(sweep["SPM"], sweep["fillage"] * 100, color=RED, lw=1.8, label="Fillage")
        ax2.axhline(85, color=RED, ls=":", lw=1); ax2.set_ylabel("Pump fillage, %"); ax2.set_ylim(0, 110)
        ax2.spines["right"].set_visible(True)
        h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, loc="lower right", frameon=False, fontsize=9)
        st.pyplot(fig)
        st.caption("Where the teal line flattens, the reservoir is the limit: more speed only lowers fillage.")
    with tab2:
        q_ipr, pwf_ipr = m.inflow_curve(Pr, J)
        fig, ax = plt.subplots(figsize=(8, 3.8))
        ax.plot(q_ipr, pwf_ipr, color=NAVY, lw=2, label=f"Reservoir inflow (J = {J:.2f})")
        for n_, c in zip([N * 0.6, N * 0.8, N, N * 1.2], [GREY, AMBER, TEAL, RED]):
            x = m.solve(**{**inp, "N": n_})
            ax.scatter(x["q_liquid"], x["pwf"], color=c, s=45, zorder=5, label=f"{n_:.1f} SPM: {x['q_liquid']:.0f} bbl/d")
        ax.set_xlabel("Liquid rate, bbl/d"); ax.set_ylabel("Flowing bottomhole pressure, psi")
        ax.legend(frameon=False, fontsize=9); st.pyplot(fig)
    with tab3:
        sens = pd.DataFrame(m.sensitivity(inp))
        fig, ax = plt.subplots(figsize=(8, 3.8))
        y = np.arange(len(sens))[::-1]
        ax.barh(y, sens["change_low"], color="#9AA5B1", label="Low value")
        ax.barh(y, sens["change_high"], color=TEAL, label="High value")
        ax.set_yticks(y); ax.set_yticklabels(sens["parameter"]); ax.axvline(0, color=GREY, lw=0.8)
        ax.set_xlabel(f"Change in liquid rate from {r['q_liquid']:.0f} bbl/d"); ax.legend(frameon=False, fontsize=9)
        st.pyplot(fig)
        st.dataframe(sens.round(2), use_container_width=True, hide_index=True)
    with tab4:
        res = pd.DataFrame([{**{kk: v for kk, v in r.items() if kk != "inputs"}}]).T.reset_index()
        res.columns = ["Result", "Value"]
        st.dataframe(res, use_container_width=True, hide_index=True)
        csv_button(sweep.round(3), "speed_sweep.csv", "Download speed sweep (CSV)")

# ------------------------------------------------------------------ 2. FILLAGE SCREENING
elif page.startswith("2"):
    st.title("Fillage screening")
    st.caption("Uses only pumping speed and pump fillage, which every pump-off controller logs.")
    mode = st.radio("Input", ["One well", "NK field wells (report data)", "Upload hourly CSV"], horizontal=True)
    if mode == "One well":
        c1, c2 = st.columns(2)
        spm = c1.number_input("Pumping speed, SPM", 0.5, 20.0, 6.0, 0.1)
        fill = c2.number_input("Pump fillage, %", 0.0, 100.0, 20.0, 1.0)
        dg = m.diagnose_fillage(spm, fill)
        k = st.columns(4)
        k[0].metric("Filled strokes/min", f"{dg['filled_strokes_per_min']:.2f}")
        k[1].metric("Wasted strokes", f"{dg['wasted_strokes']*100:.0f}%")
        k[2].metric("Speed for 85% fillage", f"{dg['spm_for_85']:.1f} SPM")
        k[3].metric("Status", dg["status"].split(" (")[0])
        st.info(dg["action"])
    elif mode.startswith("NK"):
        rows = []
        for w, spm, fill in m.NK_WELLS:
            dg = m.diagnose_fillage(spm, fill)
            rows.append(dict(Well=w, **{"Mean SPM": spm, "Mean fillage %": fill,
                                        "Filled strokes/min": round(dg["filled_strokes_per_min"], 2),
                                        "Wasted strokes %": round(dg["wasted_strokes"] * 100),
                                        "SPM for 85%": round(dg["spm_for_85"], 1), "Status": dg["status"]}))
        df = pd.DataFrame(rows).sort_values("Wasted strokes %", ascending=False)
        st.dataframe(df, use_container_width=True, hide_index=True)
        fig, ax = plt.subplots(figsize=(8, 3.4))
        cols = [RED if v >= 60 else (AMBER if v >= 25 else TEAL) for v in df["Wasted strokes %"]]
        ax.barh(df["Well"][::-1], df["Wasted strokes %"][::-1], color=cols[::-1])
        ax.set_xlabel("Share of strokes that lift no liquid, %"); st.pyplot(fig)
        csv_button(df, "nk_screening.csv")
    else:
        st.write("CSV columns needed: **well_id, SPM, pump_fillage_pct** (one row per hour).")
        up = st.file_uploader("Upload CSV", type="csv")
        if up is not None:
            raw = pd.read_csv(up)
            need = {"well_id", "SPM", "pump_fillage_pct"}
            if not need.issubset(raw.columns):
                st.error(f"Missing columns: {', '.join(sorted(need - set(raw.columns)))}")
            else:
                summ = m.summarise_hourly(raw)
                st.dataframe(summ.round(3), use_container_width=True, hide_index=True)
                csv_button(summ.round(3), "well_screening.csv")
        else:
            example = pd.DataFrame({"well_id": ["W-1"] * 4 + ["W-2"] * 4,
                                    "SPM": [5, 6, 7, 6, 4, 5, 6, 5],
                                    "pump_fillage_pct": [30, 24, 18, 25, 88, 86, 85, 87]})
            csv_button(example, "example_hourly.csv", "Download an example CSV")

# ------------------------------------------------------------------ 3. RATE FROM SETTINGS
else:
    st.title("Rate from pump settings")
    st.caption("Models fitted on 15 published field wells (Equation 10: R² = 0.77; leave-one-out error about 29%).")
    c1, c2, c3, c4 = st.columns(4)
    Dp = c1.number_input("Plunger diameter, in", 1.0, 4.0, 1.75, 0.25)
    S = c2.number_input("Stroke length, in", 20.0, 300.0, 74.0, 1.0)
    N = c3.number_input("Pumping speed, SPM", 1.0, 20.0, 11.0, 0.1)
    qm = c4.number_input("Measured rate, bbl/d (optional)", 0.0, 5000.0, 0.0, 1.0)
    out = m.predict_from_settings(Dp, S, N, qm or None)
    k = st.columns(4)
    k[0].metric("Theoretical displacement", f"{out['PD']:.0f} bbl/d")
    k[1].metric("Rate: median efficiency", f"{out['q_median_eff']:.0f} bbl/d")
    k[2].metric("Rate: log-linear model", f"{out['q_regression']:.0f} bbl/d")
    if qm:
        k[3].metric("Volumetric efficiency", f"{out['Ev']*100:.0f}%")
        (st.warning if out["below_70"] else st.success)(out["note"])
    pw = pd.DataFrame(m.PUBLISHED_WELLS, columns=["Well", "Plunger, in", "Stroke, in", "SPM", "Measured q, bbl/d"])
    pw["PD, bbl/d"] = m.displacement(pw["Stroke, in"], pw["SPM"], pw["Plunger, in"]).round(1)
    pw["Ev, %"] = (pw["Measured q, bbl/d"] / pw["PD, bbl/d"] * 100).round(1)
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.scatter(pw["PD, bbl/d"], pw["Measured q, bbl/d"], color=TEAL, label="Published wells")
    xx = np.linspace(0, max(pw["PD, bbl/d"].max(), out["PD"]) * 1.05, 10)
    for f, ls in [(1.0, "-"), (0.7, "--"), (0.5, ":")]:
        ax.plot(xx, f * xx, color=GREY, ls=ls, lw=1, label=f"Ev {int(f*100)}%")
    ax.scatter([out["PD"]], [qm or out["q_regression"]], color=RED, s=80, marker="*", zorder=5, label="Your well")
    ax.set_xlabel("Theoretical displacement, bbl/d"); ax.set_ylabel("Production, bbl/d"); ax.legend(frameon=False, fontsize=9)
    st.pyplot(fig)
    st.dataframe(pw, use_container_width=True, hide_index=True)
