"""
Compute every figure quoted in the executive deck and speaker script from the
Gold layer, with its year and measure, and write:

    deck_tools/deck_facts.json   (read by build_deck.py)
    deck_tools/FACT_CHECK.md     (human-readable audit: figure → file, year, measure)

    python deck_tools/deck_facts.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import config as C  # noqa: E402

G = C.GOLD
OUT = Path(__file__).resolve().parent
rows = []          # (key, value, display, file, year, measure)


def fact(key, value, display, file, year, measure):
    rows.append({"key": key, "value": value, "display": display, "file": file, "year": year, "measure": measure})
    return value


summary = json.loads((G / "pipeline_summary.json").read_text())
metrics = json.loads((G / "gold_model_metrics.json").read_text())
an = pd.read_csv(G / "gold_annual_citywide_trends.csv").set_index("Year")
ru = pd.read_csv(G / "gold_road_user_ksi.csv").set_index("Road_User")
pr = pd.read_csv(G / "gold_occupant_protection_ksi.csv").set_index("Protection_Group")
vt = pd.read_csv(G / "gold_vehicle_type_severity.csv").set_index("Vehicle_Tier")
mn = pd.read_csv(G / "gold_maneuver_ksi.csv").set_index("Maneuver")
hr = pd.read_csv(G / "gold_hourly_vru_lighting_profile.csv").set_index("Hour")
cc = pd.read_csv(G / "gold_corridor_capital_allocation.csv")
cu = pd.read_csv(G / "gold_corridor_road_user_ksi.csv").set_index("Corridor_Name")
dr = pd.read_csv(G / "gold_model_drivers.csv")
dq = pd.read_csv(G / "gold_data_quality_audit.csv").set_index("Attribute")
CRASH_FILE = G / "gold_chicago_crashes_clean.csv"
if not CRASH_FILE.exists():                      # the submission ships it gzipped
    CRASH_FILE = G / "gold_chicago_crashes_clean.csv.gz"
cr = pd.read_csv(CRASH_FILE, usecols=[
    "YEAR", "HOUR", "CORRIDOR_NAME", "SEVERE_INJURY_FLAG", "FATAL_FLAG", "IS_DARK", "SPEED_GE_35", "VRU_INVOLVED",
    "ANY_UNRESTRAINED", "ANY_LEFT_TURN", "ANY_HEAVY_VEHICLE"], dtype={"CORRIDOR_NAME": "category"})
F_ALL, F_AN, F_CR = "pipeline_summary.json", "gold_annual_citywide_trends.csv", "gold_chicago_crashes_clean.csv"
W = "2018–2025"

# ---- scale ------------------------------------------------------------------------
fact("crashes", summary["rows"]["crashes"], f"{summary['rows']['crashes']:,}", F_ALL, W, "crash records in window")
fact("vehicles", summary["rows"]["vehicles"], f"{summary['rows']['vehicles'] / 1e6:.2f}M", F_ALL, W, "vehicle-unit records")
fact("people", summary["rows"]["people"], f"{summary['rows']['people'] / 1e6:.2f}M", F_ALL, W, "person records")
fact("ksi_crashes", summary["ksi_crashes"], f"{summary['ksi_crashes']:,}", F_ALL, W, "KSI crashes (≥1 fatal or incapacitating)")
fact("ksi_people", summary["ksi_persons"], f"{summary['ksi_persons']:,}", F_ALL, W, "KSI people")
fact("fatal_crashes", summary["fatal_crashes"], f"{summary['fatal_crashes']:,}", F_ALL, W, "fatal crashes")

# ---- annual ---------------------------------------------------------------------------
y0, y1 = int(an.index.min()), int(an.index.max())
for col, key in [("Total_Crashes", "total"), ("Severe_Injury_Crashes", "ksi_cr"), ("KSI_Persons", "ksi_pp"),
                 ("Fatal_Injuries_CPD", "fatalities")]:
    fact(f"{key}_{y1}", int(an.loc[y1, col]), f"{int(an.loc[y1, col]):,}", F_AN, y1, col)
    fact(f"{key}_{y0}", int(an.loc[y0, col]), f"{int(an.loc[y0, col]):,}", F_AN, y0, col)
for col, key in [("Total_Crashes", "total"), ("Severe_Injury_Crashes", "ksi_cr"), ("KSI_Persons", "ksi_pp")]:
    ch = 100 * (an.loc[y1, col] / an.loc[y0, col] - 1)
    fact(f"{key}_change", ch, f"{ch:+.1f}%", F_AN, f"{y0}→{y1}", f"% change in {col}")
for u in ["Drivers", "Passengers", "Pedestrians", "Cyclists"]:
    fact(f"ksi_{u.lower()}_{y1}", int(an.loc[y1, f"KSI_{u}"]), f"{int(an.loc[y1, f'KSI_{u}']):,}", F_AN, y1, f"KSI {u.lower()}")
occ = int(an.loc[y1, "KSI_Drivers"] + an.loc[y1, "KSI_Passengers"])
vru = int(an.loc[y1, "KSI_Pedestrians"] + an.loc[y1, "KSI_Cyclists"])
tot = int(an.loc[y1, "KSI_Persons"])
fact("occ_ksi_y1", occ, f"{occ:,}", F_AN, y1, "KSI drivers + passengers")
fact("vru_ksi_y1", vru, f"{vru:,}", F_AN, y1, "KSI pedestrians + cyclists")
fact("occ_share_y1", 100 * occ / tot, f"{100 * occ / tot:.1f}%", F_AN, y1, "occupant share of KSI people")
fact("vru_share_y1", 100 * vru / tot, f"{100 * vru / tot:.1f}%", F_AN, y1, "pedestrian + cyclist share of KSI people")
fact("dark_fatal_y1", an.loc[y1, "Darkness_Fatal_Share_Pct"], f"{an.loc[y1, 'Darkness_Fatal_Share_Pct']:.0f}%", F_AN, y1,
     "share of fatal crashes in darkness / dusk / dawn")

# ---- road users (pooled) ----------------------------------------------------------------
for u in ru.index:
    fact(f"rate_{u.lower()}", ru.loc[u, "KSI_Rate_Pct"], f"{ru.loc[u, 'KSI_Rate_Pct'] + 1e-9:.1f}%", "gold_road_user_ksi.csv", W,
         f"KSI rate per {u.lower()} involved")
occ_rate = 100 * (ru.loc["Driver", "KSI_Persons"] + ru.loc["Passenger", "KSI_Persons"]) / (ru.loc["Driver", "Persons"] + ru.loc["Passenger", "Persons"])
vru_rate = 100 * (ru.loc["Pedestrian", "KSI_Persons"] + ru.loc["Cyclist", "KSI_Persons"]) / (ru.loc["Pedestrian", "Persons"] + ru.loc["Cyclist", "Persons"])
fact("occ_rate", occ_rate, f"{occ_rate:.2f}%", "gold_road_user_ksi.csv", W, "KSI rate per occupant involved")
fact("vru_rate", vru_rate, f"{vru_rate:.1f}%", "gold_road_user_ksi.csv", W, "KSI rate per pedestrian/cyclist involved")
fact("vru_multiplier", vru_rate / occ_rate, f"{vru_rate / occ_rate:.0f}×", "gold_road_user_ksi.csv", W,
     "pedestrian/cyclist vs occupant KSI rate per person")

# ---- crash-level relative risks ------------------------------------------------------------
def rr(col):
    x = cr[col].astype(str).isin(["True", "Yes", "1"])
    return (cr.loc[x, "SEVERE_INJURY_FLAG"].mean() / cr.loc[~x, "SEVERE_INJURY_FLAG"].mean(),
            cr.loc[x, "FATAL_FLAG"].mean() / cr.loc[~x, "FATAL_FLAG"].mean())
for col, key in [("IS_DARK", "dark"), ("SPEED_GE_35", "speed35"), ("VRU_INVOLVED", "vru"), ("ANY_LEFT_TURN", "left"),
                 ("ANY_HEAVY_VEHICLE", "heavy"), ("ANY_UNRESTRAINED", "unres")]:
    k, f_ = rr(col)
    fact(f"rr_ksi_{key}", k, f"{k:.1f}×", F_CR, W, f"KSI-crash rate ratio, {col}=1 vs 0")
    fact(f"rr_fatal_{key}", f_, f"{f_:.1f}×", F_CR, W, f"fatal-crash rate ratio, {col}=1 vs 0")

# ---- vehicles ----------------------------------------------------------------------------------
for t in vt.index:
    fact(f"veh_{t}", vt.loc[t, "KSI_per_1000_Units"], f"{vt.loc[t, 'KSI_per_1000_Units']:.1f}", "gold_vehicle_type_severity.csv", W,
         f"units in KSI crashes per 1,000 {t} units")
fact("moto_vs_car", vt.loc["Motorcycle / moped", "KSI_per_1000_Units"] / vt.loc["Passenger car", "KSI_per_1000_Units"],
     f"{vt.loc['Motorcycle / moped', 'KSI_per_1000_Units'] / vt.loc['Passenger car', 'KSI_per_1000_Units']:.1f}×",
     "gold_vehicle_type_severity.csv", W, "motorcycle vs passenger-car KSI per 1,000 units")
fact("car_fatal_share", vt.loc["Passenger car", "Share_of_MV_Fatal_Crashes_Pct"], f"{vt.loc['Passenger car', 'Share_of_MV_Fatal_Crashes_Pct']:.0f}%",
     "gold_vehicle_type_severity.csv", W, "share of fatal motor-vehicle crashes involving a passenger car")
fact("left_share", mn.loc["Left turn", "Share_of_MultiVehicle_KSI_Pct"], f"{mn.loc['Left turn', 'Share_of_MultiVehicle_KSI_Pct']:.0f}%",
     "gold_maneuver_ksi.csv", W, "multi-vehicle KSI crashes with ≥1 left-turning unit")
fact("straight_share", mn.loc["Straight ahead", "Share_of_MultiVehicle_KSI_Pct"], f"{mn.loc['Straight ahead', 'Share_of_MultiVehicle_KSI_Pct']:.0f}%",
     "gold_maneuver_ksi.csv", W, "multi-vehicle KSI crashes with ≥1 straight-ahead unit")

# ---- people ---------------------------------------------------------------------------------------
fact("belted_rate", pr.loc["Belted", "KSI_Rate_Pct"], f"{pr.loc['Belted', 'KSI_Rate_Pct']:.2f}%", "gold_occupant_protection_ksi.csv", W, "KSI rate, belted occupants (no airbag deployment)")
fact("unres_rate", pr.loc["Unrestrained", "KSI_Rate_Pct"], f"{pr.loc['Unrestrained', 'KSI_Rate_Pct']:.2f}%", "gold_occupant_protection_ksi.csv", W, "KSI rate, unrestrained occupants")
fact("unres_mult", pr.loc["Unrestrained", "KSI_Rate_Pct"] / pr.loc["Belted", "KSI_Rate_Pct"],
     f"{pr.loc['Unrestrained', 'KSI_Rate_Pct'] / pr.loc['Belted', 'KSI_Rate_Pct']:.1f}×", "gold_occupant_protection_ksi.csv", W, "unrestrained vs belted KSI rate")
unk = pr.loc["Occupant, restraint unknown", "Persons"] / pr.loc[["Belted", "Belted + airbag deployed", "Unrestrained", "Occupant, restraint unknown"], "Persons"].sum()
fact("restraint_unknown", 100 * unk, f"{100 * unk:.0f}%", "gold_occupant_protection_ksi.csv", W, "occupants with unknown restraint")

# ---- time of day ------------------------------------------------------------------------------------
k = cr[cr["SEVERE_INJURY_FLAG"] == 1]
h = k.groupby("HOUR").size()
eve, night = h.loc[15:20].sum(), h.loc[[21, 22, 23, 0, 1, 2]].sum()
fact("eve_share", 100 * eve / h.sum(), f"{100 * eve / h.sum():.1f}%", F_CR, W, "KSI crashes 15:00–20:59")
fact("night_share", 100 * night / h.sum(), f"{100 * night / h.sum():.1f}%", F_CR, W, "KSI crashes 21:00–02:59")
k1 = k[k["YEAR"] == y1]
fact("eve_y1", int(k1["HOUR"].between(15, 20).sum()), f"{int(k1['HOUR'].between(15, 20).sum()):,}", F_CR, y1, "KSI crashes 15:00–20:59")
fact("night_y1", int(k1["HOUR"].isin([21, 22, 23, 0, 1, 2]).sum()), f"{int(k1['HOUR'].isin([21, 22, 23, 0, 1, 2]).sum()):,}", F_CR, y1, "KSI crashes 21:00–02:59")
pk = int(hr["Darkness_Fatality_Risk_Index"].idxmax())
fact("fatal_peak_hour", pk, f"{pk}:00", "gold_hourly_vru_lighting_profile.csv", W, "hour with highest fatal-crash rate")
fact("fatal_peak_idx", hr.loc[pk, "Darkness_Fatality_Risk_Index"], f"{hr.loc[pk, 'Darkness_Fatality_Risk_Index']:.1f}×",
     "gold_hourly_vru_lighting_profile.csv", W, "fatal-crash rate at peak hour vs all-hour average")

# ---- corridors -------------------------------------------------------------------------------------------
on = k["CORRIDOR_NAME"] != "Other / non-corridor"
fact("corr_ksi_share", 100 * on.mean(), f"{100 * on.mean():.1f}%", F_CR, W, "share of KSI crashes on the 12 priority streets (whole street names)")
fact("corr_crash_share", 100 * (cr["CORRIDOR_NAME"] != "Other / non-corridor").mean(),
     f"{100 * (cr['CORRIDOR_NAME'] != 'Other / non-corridor').mean():.1f}%", F_CR, W, "share of all crashes on the 12 priority streets")
fact("corr_ksi_count", int(on.sum()), f"{int(on.sum()):,}", F_CR, W, "KSI crashes on the 12 priority streets")
top = k[on].groupby("CORRIDOR_NAME", observed=True).size().sort_values(ascending=False)
fact("top8_share", 100 * top.head(8).sum() / len(k), f"{100 * top.head(8).sum() / len(k):.1f}%", F_CR, W, "share of KSI crashes on the top-8 priority streets")
cu["tot"] = cu.sum(axis=1)
mil = cu.loc[[i for i in cu.index if i.startswith("Milwaukee")][0]]
fact("milwaukee_cyc", 100 * mil["Cyclist"] / mil["tot"], f"{100 * mil['Cyclist'] / mil['tot']:.0f}%", "gold_corridor_road_user_ksi.csv", W, "cyclist share of KSI people, Milwaukee Ave")
big4 = [i for i in cu.index if i.split(" (")[0] in ("Western Ave", "Ashland Ave", "Cicero Ave", "Pulaski Rd")]
occ4 = [(cu.loc[i, "Driver"] + cu.loc[i, "Passenger"]) / cu.loc[i, "tot"] * 100 for i in big4]
fact("big4_occ_min", min(occ4), f"{min(occ4):.0f}%", "gold_corridor_road_user_ksi.csv", W, "lowest occupant share of KSI, Western/Ashland/Cicero/Pulaski")
fact("big4_occ_max", max(occ4), f"{max(occ4):.0f}%", "gold_corridor_road_user_ksi.csv", W, "highest occupant share of KSI, Western/Ashland/Cicero/Pulaski")

# ---- model -----------------------------------------------------------------------------------------------
fact("auc_base", metrics["auc_crashes_only"], f"{metrics['auc_crashes_only']:.3f}", "gold_model_metrics.json", W, "held-out ROC-AUC, Crashes-only features")
fact("auc_tri", metrics["auc_tri_dataset"], f"{metrics['auc_tri_dataset']:.3f}", "gold_model_metrics.json", W, "held-out ROC-AUC, all three tables")
fact("auc_gain", metrics["auc_gain_pts"], f"+{metrics['auc_gain_pts']:.1f} pts", "gold_model_metrics.json", W, "ROC-AUC gain")
fact("n_test", metrics["n_test"], f"{metrics['n_test']:,}", "gold_model_metrics.json", W, "held-out test crashes")
for i, r in dr.head(5).reset_index(drop=True).iterrows():
    fact(f"driver_{i + 1}", r["Feature"], r["Feature"], "gold_model_drivers.csv", W, f"#{i + 1} feature by mean |SHAP| ({r['Dataset']})")

# ---- capital & ROI: identical to the Streamlit Capital & ROI defaults ----------------------------------------
FS, YEARS, SCALE = 0.06, C.HORIZON_YEARS, 1.0          # app defaults (fatal share slider, horizon, CRF multiplier)
val = FS * C.COST_K + (1 - FS) * C.COST_A
ann = sum(1 / (1 + C.DISCOUNT_RATE) ** t for t in range(1, YEARS + 1))


def portfolio(budget, scale=SCALE):
    c = cc.copy()
    c["saved"] = c["Projected_Annual_SII_Reduction"] * scale
    c["pv"] = c["saved"] * val * ann
    c["bcr"] = c["pv"] / (c["Est_CapEx_Millions"] * 1e6)
    c = c.sort_values("bcr", ascending=False)
    c["cum"] = c["Est_CapEx_Millions"].cumsum()
    f = c[c["cum"] <= budget + 1e-9]
    return c, f


capex_all = float(cc["Est_CapEx_Millions"].sum())
c_all, f_all = portfolio(min(40.0, capex_all))
base = int(cc["Severe_Injury_Crashes"].sum())
saved = float(f_all["saved"].sum())
fact("cap_corridors", len(f_all), str(len(f_all)), "gold_corridor_capital_allocation.csv", "plan", "corridors funded (app default budget)")
fact("cap_capex", capex_all, f"${capex_all:.1f}M", "gold_corridor_capital_allocation.csv", "plan", "total CapEx, 12 corridor packages")
fact("cap_base", base, f"{base:,}", "gold_corridor_capital_allocation.csv", W, "severe crashes / yr on the 12 streets (2018–25 average)")
fact("cap_saved_yr", saved, f"{saved:.0f}", "gold_corridor_capital_allocation.csv", "plan", "severe crashes avoided / yr (planning estimate)")
fact("cap_saved_5yr", saved * YEARS, f"{saved * YEARS:,.0f}", "gold_corridor_capital_allocation.csv", "plan", f"severe crashes avoided over {YEARS} yrs")
fact("cap_pct", 100 * saved / base, f"{100 * saved / base:.1f}%", "gold_corridor_capital_allocation.csv", "plan", "reduction on funded corridors")
fact("cap_pct_city", 100 * saved / (summary["ksi_crashes"] / summary["years"]), f"{100 * saved / (summary['ksi_crashes'] / summary['years']):.1f}%",
     "pipeline_summary.json", "plan", "reduction vs citywide average KSI crashes / yr")
fact("cap_pv", f_all["pv"].sum() / 1e6, f"${f_all['pv'].sum() / 1e6:,.0f}M", "app Capital & ROI defaults", "plan", f"{YEARS}-yr present value of avoided crash costs")
fact("cap_bcr", f_all["pv"].sum() / (capex_all * 1e6), f"{f_all['pv'].sum() / (capex_all * 1e6):.1f}×", "app Capital & ROI defaults", "plan", "portfolio benefit-cost ratio")
fact("cap_val", val, f"${val / 1e6:.2f}M", "pipeline/config.py", "2024$", "value per severe crash (6% fatal share × FHWA K + 94% × A)")
_, f_half = portfolio(capex_all, 0.5)
fact("cap_bcr_half", f_half["pv"].sum() / (capex_all * 1e6), f"{f_half['pv'].sum() / (capex_all * 1e6):.1f}×", "app Capital & ROI defaults", "plan", "BCR if interventions work half as well")
_, f15 = portfolio(15.0)
fact("cap15_n", len(f15), str(len(f15)), "app Capital & ROI", "plan", "corridors funded with a $15M budget")
fact("cap15_saved", float(f15["saved"].sum()), f"{f15['saved'].sum():.0f}", "app Capital & ROI", "plan", "severe crashes avoided / yr with $15M")
fact("cap15_bcr", f15["pv"].sum() / (f15["Est_CapEx_Millions"].sum() * 1e6), f"{f15['pv'].sum() / (f15['Est_CapEx_Millions'].sum() * 1e6):.1f}×", "app Capital & ROI", "plan", "BCR with $15M")

# ---- data quality -------------------------------------------------------------------------------------------
fact("dq_gps", dq.loc["GPS coordinates valid (in Chicago bounding box)", "Raw_Bronze_Pct"], f"{dq.iloc[0]['Raw_Bronze_Pct']:.1f}%", "gold_data_quality_audit.csv", W, "valid GPS")
fact("dq_cause", dq.loc["Informative primary cause", "Raw_Bronze_Pct"], f"{dq.loc['Informative primary cause', 'Raw_Bronze_Pct']:.1f}%", "gold_data_quality_audit.csv", W, "informative primary cause")

facts = {r["key"]: r["value"] for r in rows}
disp = {r["key"]: r["display"] for r in rows}
extra = {"portfolio_order": [n.split(" (")[0] for n in c_all["Corridor_Name"]],
         "corridors": cc.to_dict("records"), "corridor_users": cu.drop(columns="tot").reset_index().to_dict("records"),
         "annual": an.reset_index().to_dict("records"), "road_user": ru.reset_index().to_dict("records"),
         "protection": pr.reset_index().to_dict("records"), "vehicles": vt.reset_index().to_dict("records"),
         "maneuver": mn.reset_index().to_dict("records"), "hourly": hr.reset_index().to_dict("records"),
         "drivers": dr.to_dict("records"), "fs": FS, "years_h": YEARS, "y0": y0, "y1": y1}
(OUT / "deck_facts.json").write_text(json.dumps({"facts": facts, "display": disp, "data": extra}, indent=1, default=float))
md = ["# Deck fact check", "", f"Every figure in the v5 deck and script, generated from `chicago_visionzero_final/data/` "
      f"(live pull {summary['pulled_utc'][:10]}). Re-run `python deck_tools/deck_facts.py` after any pipeline run.", "",
      "| Figure | Value | Year | Measure | Source file |", "|---|---|---|---|---|"]
md += [f"| `{r['key']}` | {r['display']} | {r['year']} | {r['measure']} | {r['file']} |" for r in rows]
(OUT / "FACT_CHECK.md").write_text("\n".join(md) + "\n")
print(f"{len(rows)} figures → {OUT / 'deck_facts.json'}")
