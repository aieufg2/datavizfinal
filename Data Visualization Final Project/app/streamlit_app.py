"""
System B: Chicago Vision Zero Decision Engine (Streamlit + Plotly)

    streamlit run app/streamlit_app.py

Reads the Gold CSVs in chicago_visionzero_final/data/ (the same files the
Tableau workbook uses). The four core files are enough to run every tab;
extra tabs and charts switch on automatically after `python run_pipeline.py`.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import config as C  # noqa: E402

DATA_DIRS = {"Gold (chicago_visionzero_final/data)": C.GOLD, "Stand-in test data (data_standin)": C.GOLD_STANDIN}
# deck palette: one colour per source table, red only for alerts
CRASH, VEH, PEOPLE = "#1F3A5F", "#E08A00", "#0F9D6E"
INK, SLATE, MUTED, GRID, GREY, RED = "#1E293B", "#475569", "#94A3B8", "#E2E8F0", "#CBD5E1", "#B91C1C"

st.set_page_config(page_title="Chicago Vision Zero · Decision Engine", layout="wide", page_icon="🚦")


def style(fig, title=None, sub=None, h=380, legend=False):
    t = f"<b>{title}</b>" + (f"<br><span style='font-size:12px;color:{MUTED}'>{sub}</span>" if sub else "") if title else None
    fig.update_layout(template="simple_white", height=h, margin=dict(l=10, r=20, t=70 if title else 15, b=30),
                      title=dict(text=t, x=0, xanchor="left", font=dict(size=16, color=INK)),
                      font=dict(family="Inter, Calibri, Arial, sans-serif", size=13, color=SLATE),
                      showlegend=legend, legend=dict(orientation="h", y=1.02, x=0, yanchor="bottom"),
                      hoverlabel=dict(bgcolor="white"))
    fig.update_xaxes(showgrid=False, linecolor=GRID, ticks="")
    fig.update_yaxes(showgrid=True, gridcolor=GRID, linecolor="rgba(0,0,0,0)", ticks="", zeroline=False)
    return fig


def show(fig):
    st.plotly_chart(fig, width="stretch")


# --------------------------------------------------------------------------- data
@st.cache_data(show_spinner="Loading Gold layer…")
def load(folder: str, file_versions: tuple[tuple[str, int, int], ...]):
    d = Path(folder)
    def read(f):
        # the submission ships the 290 MB crash-level file gzipped; pandas reads either form
        for cand in (d / f, d / f"{f}.gz"):
            if cand.exists():
                return pd.read_csv(cand, low_memory=False)
        return None
    out = {k: read(f) for k, f in {
        "annual": "gold_annual_citywide_trends.csv", "corr": "gold_corridor_capital_allocation.csv",
        "hourly": "gold_hourly_vru_lighting_profile.csv", "crashes": "gold_chicago_crashes_clean.csv",
        "road_user": "gold_road_user_ksi.csv", "protection": "gold_occupant_protection_ksi.csv",
        "vehicle": "gold_vehicle_type_severity.csv", "maneuver": "gold_maneuver_ksi.csv",
        "corr_users": "gold_corridor_road_user_ksi.csv", "quality": "gold_data_quality_audit.csv",
        "drivers": "gold_model_drivers.csv", "roc": "gold_model_roc.csv"}.items()}
    out["metrics"] = json.loads((d / "gold_model_metrics.json").read_text()) if (d / "gold_model_metrics.json").exists() else None
    out["summary"] = json.loads((d / "pipeline_summary.json").read_text()) if (d / "pipeline_summary.json").exists() else None
    out["model_path"] = str(d / "gold_model_lgbm.txt") if (d / "gold_model_lgbm.txt").exists() else None
    return out


@st.cache_resource
def load_model(path: str, modified_ns: int):
    import lightgbm as lgb
    return lgb.Booster(model_file=path)


with st.sidebar:
    st.header("Data")
    choices = [k for k, v in DATA_DIRS.items() if (v / "gold_corridor_capital_allocation.csv").exists()]
    if not choices:
        st.error("No Gold files found. Run `python run_pipeline.py` first.")
        st.stop()
    src = st.radio("Gold folder", choices, index=0)
data_dir = DATA_DIRS[src]
file_versions = tuple(sorted((f.name, f.stat().st_mtime_ns, f.stat().st_size)
                             for f in data_dir.iterdir() if f.is_file()))
D = load(str(data_dir), file_versions)
S = D["summary"]
mode = (S or {}).get("data_mode")
provenance = ("Live Socrata pull" if mode == "live" else "Pipeline stand-in (synthetic test data)" if mode == "standin"
              else "Team's pre-built Gold files (not produced by run_pipeline.py)")

st.markdown("## 🚦 Chicago Vision Zero · Multi-Modal Decision Engine")
st.caption(f"System B · Streamlit + Plotly · Crashes (85ca-t3if) + Vehicles (68nd-jvt3) + People (u6pd-qa9d) · "
           f"Data: **{provenance}**" + (f", pulled {S['pulled_utc'][:10]}" if mode == "live" and S else ""))
if mode != "live":
    st.warning("These numbers are not from a live pipeline run yet. Run `python run_pipeline.py` to rebuild every "
               "chart from the Chicago Data Portal before presenting.", icon="⚠️")

cr = D["crashes"]
with st.sidebar:
    st.header("Filters")
    years = sorted(cr["YEAR"].dropna().unique().astype(int)) if cr is not None else []
    ysel = st.select_slider("Years (crash-level views)", options=years, value=(years[0], years[-1])) if len(years) > 1 else None
    corr_names = D["corr"]["Corridor_Name"].tolist()
    csel = st.multiselect("Priority corridors", corr_names, default=corr_names)
    st.caption("Years filter the crash map; corridors filter the map and corridor charts. "
               "Citywide charts, model scoring and corridor benchmarks use the full analysis window.")
    st.caption("Corridor statistics match entire street names, not the named endpoint-to-endpoint segments.")

tabs = st.tabs(["Start here", "Citywide severity", "Vehicles & people", "Hotspots", "Risk model", "Capital & ROI"])

# =========================================================================== START HERE
with tabs[0]:
    a, b = st.columns([3, 2])
    with a:
        st.markdown("""
### What this app is
**System B** in our final-project submission: the *custom Streamlit application engineered for granular
interactivity, dynamic user inputs and machine-learning model inference* that the brief asks for. It sits beside
**System A**, the Tableau Enterprise Macro Monitor, which is built for broad KPI monitoring.

| | System A · Tableau | System B · this app |
|---|---|---|
| Audience | Operating committee, board | CDOT planners, analysts |
| Question | *Are we on track?* | *What if we act here, and what will it buy?* |
| Interaction | KPI filters, map, drill-down | Sliders, scenario scoring, budget allocation |
| Data | the same Gold CSVs | the same Gold CSVs + the trained LightGBM model |

### How to use it (live demo path)
1. **Citywide severity**: the dual-nature crisis, with crashes and KSI normalized to the same index.
2. **Vehicles & people**: vehicle mass, maneuvers, restraint and the 24-hour risk cycle.
3. **Hotspots**: filter the map, then read each corridor's bullet graph against its target and SLA threshold.
4. **Risk model**: move the inputs and the LightGBM model scores the crash live.
5. **Capital & ROI**: set a budget; the engine funds the highest-return corridors and shows the waterfall.
""")
    with b:
        if S:
            st.markdown("### This data build")
            st.json({k: S[k] for k in ["data_mode", "window", "crashes_in_window", "ksi_crashes", "ksi_persons"] if k in S})
        q = D["quality"]
        if q is not None:
            fig = go.Figure()
            qq = q.dropna(subset=["Raw_Bronze_Pct"]).iloc[::-1]
            fig.add_bar(y=qq["Attribute"], x=qq["Raw_Bronze_Pct"], orientation="h", marker_color=GREY, name="Raw (Bronze)",
                        text=qq["Raw_Bronze_Pct"].map("{:.0f}%".format), textposition="outside", cliponaxis=False)
            fig.update_xaxes(range=[0, 110], showticklabels=False)
            show(style(fig, "Data quality audit", "informative fill rate in the raw Socrata tables", 330))

# =========================================================================== CITYWIDE
with tabs[1]:
    an = D["annual"]
    c = st.columns(4)
    last = an.iloc[-1]
    c[0].metric(f"KSI crashes {int(last['Year'])}", f"{int(last['Severe_Injury_Crashes']):,}",
                f"{int(last['Severe_Injury_Crashes'] - an.iloc[-2]['Severe_Injury_Crashes']):+,} vs prior yr", delta_color="inverse")
    c[1].metric(f"Total crashes {int(last['Year'])}", f"{int(last['Total_Crashes']):,}")
    c[2].metric("Fatalities", f"{int(last['Fatal_Injuries_CPD']):,}")
    c[3].metric("Fatal crashes in darkness", f"{last['Darkness_Fatal_Share_Pct']:.0f}%")
    l, r = st.columns([3, 2])
    with l:  # normalized dual view (brief: "normalized dual-axis views")
        base = an.iloc[0]
        fig = go.Figure()
        for col, lab, colr, w in [("Total_Crashes", "All crashes", GREY, 2.5), ("Severe_Injury_Crashes", "KSI crashes", RED, 3.5)]:
            idx = 100 * an[col] / base[col]
            fig.add_scatter(x=an["Year"], y=idx, mode="lines+markers", line=dict(color=colr, width=w), name=lab,
                            customdata=an[col], hovertemplate=f"{lab} %{{x}}: %{{customdata:,}} (index %{{y:.0f}})<extra></extra>")
            fig.add_annotation(x=an["Year"].iloc[-1], y=idx.iloc[-1], text=f"<b>{lab}</b>", showarrow=False,
                               xanchor="left", xshift=8, font=dict(color=colr))
        fig.add_hline(y=100, line=dict(color=GRID))
        show(style(fig, "Crash volume vs severity, indexed", f"{int(base['Year'])} = 100 · same scale, two measures"))
    with r:
        ru = D["road_user"]
        if ru is not None:
            fig = go.Figure(go.Bar(x=ru["Road_User"], y=ru["KSI_Rate_Pct"], text=ru["KSI_Rate_Pct"].map("{:.1f}%".format),
                                   textposition="outside", cliponaxis=False,
                                   marker_color=[MUTED, MUTED, RED, RED]))
            fig.update_yaxes(rangemode="tozero", showticklabels=False, showgrid=False)
            show(style(fig, "KSI rate per person involved", "pedestrians and cyclists vs vehicle occupants"))
        else:
            fig = go.Figure()
            fig.add_bar(x=an["Year"], y=an["Pedestrian_Crashes"], name="Pedestrian", marker_color=PEOPLE)
            fig.add_bar(x=an["Year"], y=an["Cyclist_Crashes"], name="Cyclist", marker_color=VEH)
            fig.update_layout(barmode="group")
            show(style(fig, "Pedestrian & cyclist crashes per year", None, legend=True))
    if {"KSI_Drivers", "KSI_Pedestrians"} <= set(an.columns):
        fig = go.Figure()
        for u, colr in [("Drivers", CRASH), ("Passengers", "#5B7DA6"), ("Pedestrians", PEOPLE), ("Cyclists", VEH)]:
            fig.add_bar(x=an["Year"], y=an[f"KSI_{u}"], name=u, marker_color=colr)
        fig.update_layout(barmode="stack", bargap=0.35)
        show(style(fig, "KSI people per year by road user", "People table (u6pd-qa9d)", 340, legend=True))

# =========================================================================== VEHICLES & PEOPLE
with tabs[2]:
    l, r = st.columns(2)
    with l:
        v = D["vehicle"]
        if v is not None:
            v = v[~v["Vehicle_Tier"].isin(["Non-motor unit", "Other / unknown"])].sort_values("KSI_per_1000_Units")
            heavy = v["Vehicle_Tier"].isin(C.HEAVY_TIERS)
            fig = go.Figure(go.Bar(y=v["Vehicle_Tier"], x=v["KSI_per_1000_Units"], orientation="h",
                                   marker_color=np.where(heavy, VEH, GREY), text=v["KSI_per_1000_Units"].map("{:.1f}".format),
                                   textposition="outside", cliponaxis=False))
            fig.update_xaxes(showticklabels=False)
            show(style(fig, "KSI crashes per 1,000 vehicle units", "Vehicles table (68nd-jvt3) · orange = heavy / high-profile"))
        else:
            st.info("Vehicle-type severity appears after `python run_pipeline.py` (needs the Vehicles table).")
        m = D["maneuver"]
        if m is not None:
            m = m[~m["Maneuver"].isin(["Other / unknown"])].sort_values("Share_of_MultiVehicle_KSI_Pct")
            fig = go.Figure(go.Bar(y=m["Maneuver"], x=m["Share_of_MultiVehicle_KSI_Pct"], orientation="h",
                                   marker_color=np.where(m["Maneuver"].eq("Left turn"), VEH, GREY),
                                   text=m["Share_of_MultiVehicle_KSI_Pct"].map("{:.0f}%".format), textposition="outside", cliponaxis=False))
            fig.update_xaxes(showticklabels=False)
            show(style(fig, "Pre-crash maneuvers in multi-vehicle KSI crashes", "% of crashes with ≥1 unit making the maneuver"))
    with r:
        p = D["protection"]
        if p is not None:
            p = p.sort_values("KSI_Rate_Pct")
            fig = go.Figure(go.Bar(y=p["Protection_Group"], x=p["KSI_Rate_Pct"], orientation="h",
                                   marker_color=np.where(p["Protection_Group"].isin(["Unrestrained", "Unprotected (ped / cyclist)"]), RED, GREY),
                                   text=p["KSI_Rate_Pct"].map("{:.1f}%".format), textposition="outside", cliponaxis=False))
            fig.update_xaxes(showticklabels=False)
            show(style(fig, "KSI probability by occupant protection", "People table (u6pd-qa9d)"))
        else:
            st.info("Occupant-protection rates appear after `python run_pipeline.py` (needs the People table).")
        h = D["hourly"]
        fig = go.Figure()
        fig.add_bar(x=h["Hour"], y=h["VRU_Collisions"], marker_color=PEOPLE, name="Pedestrian + cyclist crashes / yr",
                    hovertemplate="%{x}:00 · %{y} VRU crashes<extra></extra>")
        fig.add_scatter(x=h["Hour"], y=h["Darkness_Fatality_Risk_Index"], yaxis="y2", mode="lines+markers",
                        line=dict(color=RED, width=2.5), name="Fatality risk index (1 = average)")
        fig.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False, rangemode="tozero", title=None),
                          bargap=0.15)
        fig.update_yaxes(rangemode="tozero")
        fig.update_xaxes(dtick=3)
        show(style(fig, "24-hour cycle: exposure vs lethality", "bars = VRU crashes (left) · line = fatality risk index (right)", 380, legend=True))

# =========================================================================== HOTSPOTS
with tabs[3]:
    f = cr.copy()
    if ysel:
        f = f[f["YEAR"].between(*ysel)]
    f = f[f["CORRIDOR_NAME"].isin(csel) | ~f["CORRIDOR_NAME"].isin(corr_names)]
    sev_only = st.toggle("Severe (KSI) crashes only", value=True)
    vru_only = st.toggle("Pedestrian / cyclist crashes only", value=False)
    g = f.dropna(subset=["LATITUDE", "LONGITUDE"])
    if sev_only:
        g = g[g["SEVERE_INJURY_FLAG"] == 1]
    if vru_only:
        g = g[g["VRU_INVOLVED"] == "Yes"]
    l, r = st.columns([3, 2])
    with l:
        g = g.sample(min(len(g), 25_000), random_state=1)
        fig = go.Figure(go.Scattermap(
            lat=g["LATITUDE"], lon=g["LONGITUDE"], mode="markers",
            marker=dict(size=6, color=np.where(g["VRU_INVOLVED"] == "Yes", PEOPLE, CRASH), opacity=0.55),
            text=g["CORRIDOR_NAME"], hovertemplate="%{text}<extra></extra>"))
        fig.update_layout(map=dict(style="carto-positron", center=dict(lat=41.84, lon=-87.68), zoom=9.4),
                          height=600, margin=dict(l=0, r=0, t=0, b=0))
        st.caption(f"{len(g):,} crashes shown · green = pedestrian/cyclist involved · navy = vehicle occupants only")
        show(fig)
    with r:  # bullet graphs (brief + Stephen Few): actual vs target band vs SLA threshold
        cc = D["corr"][D["corr"]["Corridor_Name"].isin(csel)].sort_values("Severe_Injury_Crashes")
        fig = go.Figure()
        short = cc["Corridor_Name"].str.replace(r"\s*\(.*\)", "", regex=True)
        mx = cc["Severe_Injury_Crashes"].max() * 1.15
        fig.add_bar(y=short, x=[mx] * len(cc), orientation="h", marker_color="#F1F5F9", hoverinfo="skip", width=0.8)
        fig.add_bar(y=short, x=cc["SLA_Critical_Threshold"], orientation="h", marker_color="#E2E8F0", hoverinfo="skip", width=0.8)
        fig.add_bar(y=short, x=cc["SII_Target_Benchmark"], orientation="h", marker_color="#CBD5E1", hoverinfo="skip", width=0.8)
        over = cc["Severe_Injury_Crashes"] > cc["SLA_Critical_Threshold"]
        fig.add_bar(y=short, x=cc["Severe_Injury_Crashes"], orientation="h", width=0.3,
                    marker_color=np.where(over, RED, CRASH), customdata=np.c_[cc["SII_Target_Benchmark"], cc["SLA_Critical_Threshold"]],
                    hovertemplate="%{y}: %{x} severe/yr · target %{customdata[0]} · SLA %{customdata[1]}<extra></extra>")
        fig.update_layout(barmode="overlay")
        fig.update_xaxes(range=[0, mx])
        show(style(fig, "Corridor bullet graphs", "bar = severe crashes / yr · bands = target (68%) and SLA alert (85%) · red = above SLA", 600))
    cu = D["corr_users"]
    if cu is not None:
        cu = cu[cu["Corridor_Name"].isin(csel)].copy()
        cu["tot"] = cu[["Driver", "Passenger", "Pedestrian", "Cyclist"]].sum(axis=1)
        cu = cu.sort_values("tot")
        fig = go.Figure()
        for u, colr in [("Driver", CRASH), ("Passenger", "#5B7DA6"), ("Pedestrian", PEOPLE), ("Cyclist", VEH)]:
            fig.add_bar(y=cu["Corridor_Name"].str.replace(r"\s*\(.*\)", "", regex=True), x=100 * cu[u] / cu["tot"],
                        orientation="h", name=u, marker_color=colr, hovertemplate=f"{u}: %{{x:.0f}}%<extra></extra>")
        fig.update_layout(barmode="stack")
        fig.update_xaxes(ticksuffix="%")
        show(style(fig, "Who gets hurt on each corridor", "% of KSI people by road user: tailor the engineering", 420, legend=True))

# =========================================================================== RISK MODEL
with tabs[4]:
    M = D["metrics"]
    if M and D["model_path"]:
        c = st.columns(3)
        c[0].metric("ROC-AUC, crashes-only", f"{M['auc_crashes_only']:.3f}")
        c[1].metric("ROC-AUC, tri-dataset", f"{M['auc_tri_dataset']:.3f}", f"{M['auc_gain_pts']:+.1f} pts")
        c[2].metric("Held-out test crashes", f"{M['n_test']:,}")
        l, r = st.columns([3, 2])
        with l:
            dr = D["drivers"].sort_values("Mean_Abs_SHAP")
            colr = dr["Dataset"].map({"Crashes": CRASH, "Vehicles": VEH, "People": PEOPLE})
            lab = dr["Relative_Risk"].map(lambda x: f"  {x:.1f}× risk" if pd.notna(x) else "")
            fig = go.Figure(go.Bar(y=dr["Feature"], x=dr["Mean_Abs_SHAP"], orientation="h", marker_color=colr,
                                   text=lab, textposition="outside", cliponaxis=False))
            fig.update_xaxes(title="mean |SHAP| (impact on log-odds of KSI)")
            show(style(fig, "What drives KSI risk", "LightGBM TreeSHAP · navy = Crashes, orange = Vehicles, green = People · label = unadjusted relative risk", 520))
        with r:
            st.markdown("#### Score a crash scenario")
            model_path = Path(D["model_path"])
            booster = load_model(str(model_path), model_path.stat().st_mtime_ns)
            x = {}
            x["POSTED_SPEED_LIMIT"] = st.select_slider("Posted speed (mph)", C.LEGAL_SPEEDS, value=30)
            x["SPEED_GE_35"] = float(x["POSTED_SPEED_LIMIT"] >= 35)
            x["HOUR"] = st.slider("Hour of day", 0, 23, 21)
            x["IS_DARK"] = float(st.checkbox("Dark / dusk / dawn", value=True))
            x["INTERSECTION"] = float(st.checkbox("At an intersection", value=True))
            ctrl = st.radio("Traffic control", ["Signal", "None", "Other"], horizontal=True)
            x["SIGNALIZED"], x["NO_CONTROL"] = float(ctrl == "Signal"), float(ctrl == "None")
            x["WET_SURFACE"] = float(st.checkbox("Wet / icy surface"))
            x["HIT_AND_RUN"] = float(st.checkbox("Hit-and-run"))
            who = st.radio("Vulnerable road user", ["None", "Pedestrian", "Cyclist"], horizontal=True)
            x["PED_INVOLVED"], x["CYC_INVOLVED"] = float(who == "Pedestrian"), float(who == "Cyclist")
            x["ANY_UNRESTRAINED"] = float(st.checkbox("Unrestrained occupant"))
            x["ANY_IMPAIRED"] = float(st.checkbox("Impaired driver"))
            x["ANY_HEAVY_VEHICLE"] = float(st.checkbox("SUV / pickup / truck involved", value=True))
            x["ANY_LEFT_TURN"] = float(st.checkbox("Left-turn maneuver"))
            x["MOTOR_UNITS"] = float(st.slider("Motor vehicles involved", 1, 4, 2))
            row = pd.DataFrame([[x[f] for f in M["features"]]], columns=M["features"])
            p = float(booster.predict(row)[0])
            base = M["ksi_rate_pct"] / 100
            st.metric("Predicted KSI probability", f"{100 * p:.1f}%", f"{p / base:.1f}× the average crash", delta_color="inverse")
        if D["roc"] is not None:
            fig = go.Figure()
            fig.add_scatter(x=[0, 1], y=[0, 1], mode="lines", line=dict(color=GRID))
            fig.add_scatter(x=D["roc"]["FPR"], y=D["roc"]["TPR"], mode="lines", line=dict(color=CRASH, width=3))
            fig.update_xaxes(title="false positive rate", range=[0, 1])
            fig.update_yaxes(title="true positive rate", range=[0, 1])
            show(style(fig, f"ROC curve · tri-dataset AUC {M['auc_tri_dataset']:.3f}", "held-out 25% test set", 340))
    else:
        st.info("The LightGBM model is trained by `python run_pipeline.py`. Until then, this tab shows the empirical "
                "KSI rate for any combination of conditions in the crash-level Gold file.")
        f = cr.copy()
        c1, c2, c3 = st.columns(3)
        spd = c1.multiselect("Posted speed", sorted(f["POSTED_SPEED_LIMIT"].dropna().unique()), default=None)
        lit = c2.multiselect("Lighting", sorted(f["LIGHTING_CONDITION"].dropna().unique()))
        vru = c3.radio("Pedestrian / cyclist involved", ["Any", "Yes", "No"], horizontal=True)
        if spd:
            f = f[f["POSTED_SPEED_LIMIT"].isin(spd)]
        if lit:
            f = f[f["LIGHTING_CONDITION"].isin(lit)]
        if vru != "Any":
            f = f[f["VRU_INVOLVED"] == vru]
        base = cr["SEVERE_INJURY_FLAG"].mean()
        rate = f["SEVERE_INJURY_FLAG"].mean() if len(f) else np.nan
        st.metric("KSI rate for these conditions", f"{100 * rate:.1f}%" if len(f) else "–",
                  f"{rate / base:.1f}× the average" if len(f) else None, delta_color="inverse")
        st.caption(f"{len(f):,} crashes match.")

# =========================================================================== CAPITAL & ROI
with tabs[5]:
    cc = D["corr"][D["corr"]["Corridor_Name"].isin(csel)].copy()
    a, b, c = st.columns(3)
    budget = a.slider("Capital budget ($M)", 0.0, float(round(cc["Est_CapEx_Millions"].sum() + 5, 0)),
                      float(min(40.0, cc["Est_CapEx_Millions"].sum())), 0.5)
    years = b.slider("Horizon (years)", 1, 10, 5)
    scale = c.slider("Effectiveness vs plan (CRF multiplier)", 0.5, 1.5, 1.0, 0.05,
                     help="Stress-test: 0.5 = interventions work half as well as planned")
    v1, v2, v3 = st.columns(3)
    fatal_share = v1.slider("Fatal share of severe crashes", 0.0, 0.3, 0.06, 0.01)
    cost_k = v2.number_input("Value per fatal crash ($)", value=C.COST_K, step=250_000)
    cost_a = v3.number_input("Value per serious-injury crash ($)", value=C.COST_A, step=25_000)
    disc = C.DISCOUNT_RATE
    val = fatal_share * cost_k + (1 - fatal_share) * cost_a
    annuity = sum(1 / (1 + disc) ** t for t in range(1, years + 1))
    cc["saved_yr"] = cc["Projected_Annual_SII_Reduction"] * scale
    cc["pv"] = cc["saved_yr"] * val * annuity
    cc["bcr"] = cc["pv"] / (cc["Est_CapEx_Millions"] * 1e6)
    cc = cc.sort_values("bcr", ascending=False)
    cc["cum"] = cc["Est_CapEx_Millions"].cumsum()
    fund = cc[cc["cum"] <= budget + 1e-9]
    base_sev = cc["Severe_Injury_Crashes"].sum()
    saved = fund["saved_yr"].sum()
    k = st.columns(4)
    k[0].metric("Corridors funded", f"{len(fund)} of {len(cc)}", f"${fund['Est_CapEx_Millions'].sum():.1f}M committed")
    k[1].metric(f"Severe crashes avoided over {years} yrs", f"{saved * years:,.0f}",
                f"{-100 * saved / max(base_sev, 1):.1f}% on funded corridors / yr", delta_color="inverse")
    k[2].metric(f"{years}-yr present value", f"${fund['pv'].sum() / 1e6:,.0f}M")
    k[3].metric("Portfolio benefit-cost ratio", f"{fund['pv'].sum() / max(fund['Est_CapEx_Millions'].sum() * 1e6, 1):.1f}×")
    l, r = st.columns([3, 2])
    with l:  # waterfall: baseline → each funded corridor → residual
        names = fund["Corridor_Name"].str.replace(r"\s*\(.*\)", "", regex=True).tolist()
        fig = go.Figure(go.Waterfall(
            x=["Baseline"] + names + ["Residual"], measure=["absolute"] + ["relative"] * len(fund) + ["total"],
            y=[base_sev] + (-fund["saved_yr"]).tolist() + [0],
            text=[f"{base_sev:,.0f}"] + [f"−{s:.0f}" for s in fund["saved_yr"]] + [f"{base_sev - saved:,.0f}"],
            textposition="outside", cliponaxis=False, decreasing=dict(marker=dict(color=PEOPLE)),
            totals=dict(marker=dict(color=CRASH)), increasing=dict(marker=dict(color=CRASH)), connector=dict(line=dict(color=GRID))))
        fig.update_yaxes(rangemode="tozero", showticklabels=False, showgrid=False)
        show(style(fig, "Severe crashes per year on selected corridors: baseline → residual",
                   "funded in benefit-cost order until the budget runs out · zero-based", 440))
    with r:
        t = cc[["Corridor_Name", "Recommended_Intervention", "Est_CapEx_Millions", "saved_yr", "bcr"]].copy()
        t["Funded"] = t["Corridor_Name"].isin(fund["Corridor_Name"])
        t.columns = ["Corridor", "Intervention", "CapEx $M", "Severe / yr avoided", "BCR", "Funded"]
        st.dataframe(t.round({"Severe / yr avoided": 1, "BCR": 1}), hide_index=True, width="stretch", height=440)
    st.caption(f"Value per severe crash ${val / 1e6:.2f}M = fatal share × K-crash cost + (1 − share) × A-crash cost "
               "(FHWA comprehensive crash costs, 2024$). Reductions come from the corridor plan in pipeline/config.py.")
