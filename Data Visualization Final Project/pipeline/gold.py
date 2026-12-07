"""
GOLD: analytics marts for Tableau (System A), Streamlit (System B) and the deck.

The first four files keep the exact column names the team's Tableau workbook and
charts already use; the rest add the Vehicles / People / model evidence for
slides 4-8. All CSVs are flat, typed and ready for Tableau.
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime

import numpy as np
import pandas as pd

from . import config as C

ROAD_USERS = ["Driver", "Passenger", "Pedestrian", "Cyclist"]


def pct(a, b):
    return round(100 * a / b, 2) if b else np.nan


def annual(df, pe):
    rows = []
    for y, g in df.groupby("YEAR"):
        fat = g[g["IS_FATAL"]]
        p = pe[pe["CRASH_RECORD_ID"].isin(g["CRASH_RECORD_ID"]) & pe["IS_KSI"]]
        r = {"Year": int(y), "Total_Crashes": len(g), "Injury_Crashes": int(g["IS_INJURY"].sum()),
             "Severe_Injury_Crashes": int(g["IS_KSI"].sum()),
             "Fatal_Injuries_CPD": int(g["INJURIES_FATAL"].fillna(0).sum()),
             "Cyclist_Crashes": int(g["CYC_INVOLVED"].sum()), "Pedestrian_Crashes": int(g["PED_INVOLVED"].sum()),
             "Darkness_Fatal_Share_Pct": pct(fat["IS_DARK"].sum(), len(fat)), "KSI_Persons": len(p)}
        for u in ROAD_USERS:
            r[f"KSI_{u}s"] = int((p["ROAD_USER"] == u).sum())
        rows.append(r)
    return pd.DataFrame(rows)


def corridors(df, pe, years):
    out = []
    for name, key, ctype, interv, capex, crf in C.CORRIDOR_PLAN:
        g = df[df["CORRIDOR_NAME"] == name]
        ksi = g[g["IS_KSI"]]
        sev_yr = len(ksi) / years
        fat_share = ksi["IS_FATAL"].mean() if len(ksi) else 0
        value = fat_share * C.COST_K + (1 - fat_share) * C.COST_A
        annuity = sum(1 / (1 + C.DISCOUNT_RATE) ** t for t in range(1, C.HORIZON_YEARS + 1))
        red = sev_yr * crf
        out.append({
            "Corridor_Name": name, "Corridor_Type": ctype,
            "Annual_Crashes": round(len(g) / years), "Severe_Injury_Crashes": round(sev_yr),
            "VRU_Crashes": round(g["VRU"].sum() / years),
            "Darkness_Severe_Pct": pct(ksi["IS_DARK"].sum(), len(ksi)),
            "Posted_Speed_MPH": int(g["POSTED_SPEED_LIMIT"].mode().iloc[0]) if len(g) else np.nan,
            "Recommended_Intervention": interv, "Est_CapEx_Millions": capex,
            "Projected_Annual_SII_Reduction": round(red),
            "Benefit_Cost_Ratio": round(red * value * annuity / (capex * 1e6), 1) if capex else np.nan,
            "SII_Target_Benchmark": round(sev_yr * C.TARGET_FACTOR), "SLA_Critical_Threshold": round(sev_yr * C.SLA_FACTOR),
            "Crash_Reduction_Factor": crf, "Fatal_Share_Pct": pct(ksi["IS_FATAL"].sum(), len(ksi)),
        })
    return pd.DataFrame(out).sort_values("Severe_Injury_Crashes", ascending=False)


def hourly(df, years):
    g = df.groupby("HOUR")
    fat_rate = df["IS_FATAL"].mean()
    h = pd.DataFrame({
        "Hour": range(24),
        "Total_Crashes_Index": (g.size() / years).reindex(range(24), fill_value=0).round().astype(int).values,
        "VRU_Collisions": (g["VRU"].sum() / years).reindex(range(24), fill_value=0).round().astype(int).values,
        "Darkness_Fatality_Risk_Index": (g["IS_FATAL"].mean() / fat_rate).reindex(range(24)).round(2).values,
        "KSI_Crashes_Per_Year": (g["IS_KSI"].sum() / years).reindex(range(24), fill_value=0).round(1).values,
        "Dark_Share_Pct": (100 * g["IS_DARK"].mean()).reindex(range(24)).round(1).values,
    })
    return h


def road_user(pe):
    rows = []
    tot = pe["IS_KSI"].sum()
    for u in ROAD_USERS:
        g = pe[pe["ROAD_USER"] == u]
        rows.append({"Road_User": u, "Persons": len(g), "KSI_Persons": int(g["IS_KSI"].sum()),
                     "KSI_Rate_Pct": pct(g["IS_KSI"].sum(), len(g)), "Share_of_KSI_Pct": pct(g["IS_KSI"].sum(), tot)})
    return pd.DataFrame(rows)


def vehicles(ve, df):
    v = ve[ve["IS_MOTOR"]].merge(df[["CRASH_RECORD_ID", "IS_KSI", "IS_FATAL"]], on="CRASH_RECORD_ID")
    fatal_crashes = v[v["IS_FATAL"]]["CRASH_RECORD_ID"].nunique()
    # Units_In_KSI_Crashes counts vehicle units; *_Crashes_Involved count distinct crashes (a crash with
    # two SUVs counts once), so the fatal share can never exceed 100%.
    t = v.groupby("VEHICLE_TIER").agg(Units=("CRASH_UNIT_ID", "size"), Units_In_KSI_Crashes=("IS_KSI", "sum"))
    dist = v.drop_duplicates(["VEHICLE_TIER", "CRASH_RECORD_ID"])
    t["KSI_Crashes_Involved"] = dist[dist["IS_KSI"]].groupby("VEHICLE_TIER").size()
    t["Fatal_Crashes_Involved"] = dist[dist["IS_FATAL"]].groupby("VEHICLE_TIER").size()
    t = t.fillna(0).astype(int).reset_index()
    t["KSI_per_1000_Units"] = (1000 * t["Units_In_KSI_Crashes"] / t["Units"]).round(2)
    t["Share_of_MV_Fatal_Crashes_Pct"] = (100 * t["Fatal_Crashes_Involved"] / max(fatal_crashes, 1)).round(1)
    t = t.rename(columns={"VEHICLE_TIER": "Vehicle_Tier"}).sort_values("KSI_per_1000_Units", ascending=False)
    multi = df[(df["MOTOR_UNITS"] >= 2) & df["IS_KSI"]]["CRASH_RECORD_ID"]
    mm = v[v["CRASH_RECORD_ID"].isin(multi)]
    man = (mm.groupby("MANEUVER_GROUP")["CRASH_RECORD_ID"].nunique() / max(len(multi), 1) * 100).round(1)
    man = man.reset_index().rename(columns={"MANEUVER_GROUP": "Maneuver", "CRASH_RECORD_ID": "Share_of_MultiVehicle_KSI_Pct"})
    return t, man.sort_values("Share_of_MultiVehicle_KSI_Pct", ascending=False)


def protection(pe):
    g = pe.groupby("PROTECTION").agg(Persons=("IS_KSI", "size"), KSI_Persons=("IS_KSI", "sum")).reset_index()
    g["KSI_Rate_Pct"] = (100 * g["KSI_Persons"] / g["Persons"]).round(2)
    return g.rename(columns={"PROTECTION": "Protection_Group"}).sort_values("KSI_Rate_Pct", ascending=False)


def corridor_road_user(df, pe):
    p = pe[pe["IS_KSI"]].merge(df[["CRASH_RECORD_ID", "CORRIDOR_NAME"]], on="CRASH_RECORD_ID")
    p = p[p["CORRIDOR_NAME"] != "Other / non-corridor"]
    t = p.groupby(["CORRIDOR_NAME", "ROAD_USER"]).size().unstack(fill_value=0).reindex(columns=ROAD_USERS, fill_value=0)
    return t.reset_index().rename(columns={"CORRIDOR_NAME": "Corridor_Name"})


def quality(raw, df):
    cr = raw["crashes"]
    pp = raw["people"]
    drv = pp[pp["PERSON_TYPE"].str.upper() == "DRIVER"] if len(pp) else pp

    def informative(s):
        u = s.astype("string").str.upper().str.strip()
        return 100 * float((u.notna() & ~u.isin(["", "UNKNOWN", "UNABLE TO DETERMINE", "NOT APPLICABLE", "UNKNOWN/NA",
                                                  "USAGE UNKNOWN", "DEPLOYMENT UNKNOWN"])).mean())
    lat = pd.to_numeric(cr["LATITUDE"], errors="coerce").astype(float)
    rows = [
        ("GPS coordinates valid (in Chicago bounding box)", 100 * float(lat.between(C.LAT_MIN, C.LAT_MAX).mean()),
         100 * float(df["GEO_VALID"].mean())),
        ("Informative primary cause", informative(cr["PRIM_CONTRIBUTORY_CAUSE"]),
         informative(df["PRIM_CONTRIBUTORY_CAUSE"])),
        ("Traffic-control device condition informative", informative(cr["DEVICE_CONDITION"]),
         informative(df["DEVICE_CONDITION"])),
        ("Lighting condition informative", informative(cr["LIGHTING_CONDITION"]), informative(df["LIGHTING_CONDITION"])),
        ("Occupant restraint informative (drivers)", informative(drv["SAFETY_EQUIPMENT"]) if len(drv) else np.nan, np.nan),
        ("Vehicle type informative", informative(raw["vehicles"]["VEHICLE_TYPE"]), np.nan),
        ("Posted speed is a legal limit", 100 * float(pd.to_numeric(cr["POSTED_SPEED_LIMIT"], errors="coerce").isin(C.LEGAL_SPEEDS).mean()), 100.0),
    ]
    return pd.DataFrame(rows, columns=["Attribute", "Raw_Bronze_Pct", "Gold_Pct"]).round(1)


def hotspot_grid(clean: pd.DataFrame) -> pd.DataFrame:
    """~0.25-mile grid cells × year × road-user class: a small, map-ready extract for Tableau (System A)."""
    g = clean[clean["GEO_VALID"].astype(str).isin(["True", "1"])].copy()
    lat_step, lon_step = 0.0036, 0.0048          # ≈ 0.25 mi at Chicago's latitude
    g["Latitude"] = ((g["LATITUDE"] // lat_step) * lat_step + lat_step / 2).round(5)
    g["Longitude"] = ((g["LONGITUDE"] // lon_step) * lon_step + lon_step / 2).round(5)
    g["Cell_ID"] = g["Latitude"].astype(str) + "_" + g["Longitude"].astype(str)
    ped = g["PED_INVOLVED"].astype(str).isin(["True", "1"])
    cyc = g["CYC_INVOLVED"].astype(str).isin(["True", "1"])
    g["Road_User_Class"] = np.select([ped, cyc], ["Pedestrian involved", "Cyclist involved"], "Motorist only")
    out = (g.groupby(["Cell_ID", "Latitude", "Longitude", "YEAR", "Road_User_Class", "CORRIDOR_NAME"], observed=True)
           .agg(Crashes=("SEVERE_INJURY_FLAG", "size"), KSI_Crashes=("SEVERE_INJURY_FLAG", "sum"),
                Fatal_Crashes=("FATAL_FLAG", "sum")).reset_index())
    return out.rename(columns={"YEAR": "Year", "CORRIDOR_NAME": "Corridor_Name"})


def run(raw, df, pe, ve, manifest, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    if out_dir == C.GOLD and any(out_dir.glob("*.csv")):
        bak = out_dir / f"_previous_{datetime.now():%Y%m%d_%H%M%S}"
        bak.mkdir()
        for f in out_dir.glob("*.*"):
            shutil.copy2(f, bak / f.name)
        print(f"  backed up previous Gold files to {bak.name}/")
    years = df["YEAR"].nunique()
    marts = {
        "gold_annual_citywide_trends.csv": annual(df, pe),
        "gold_corridor_capital_allocation.csv": corridors(df, pe, years),
        "gold_hourly_vru_lighting_profile.csv": hourly(df, years),
        "gold_road_user_ksi.csv": road_user(pe),
        "gold_occupant_protection_ksi.csv": protection(pe),
        "gold_corridor_road_user_ksi.csv": corridor_road_user(df, pe),
        "gold_data_quality_audit.csv": quality(raw, df),
    }
    vt, man = vehicles(ve, df)
    marts["gold_vehicle_type_severity.csv"] = vt
    marts["gold_maneuver_ksi.csv"] = man
    clean = df.assign(VRU_INVOLVED=np.where(df["VRU"], "Yes", "No"), SEVERE_INJURY_FLAG=df["IS_KSI"].astype(int),
                      FATAL_FLAG=df["IS_FATAL"].astype(int))
    clean_cols = ["CRASH_RECORD_ID", "YEAR", "HOUR", "CORRIDOR_NAME", "LIGHTING_CONDITION", "VRU_INVOLVED",
                  "SEVERE_INJURY_FLAG", "PRIM_CAUSE_CLEAN", "POSTED_SPEED_LIMIT", "LATITUDE", "LONGITUDE",
                  # extras for Tableau filters / Streamlit
                  "CRASH_DATE", "MONTH", "DOW", "STREET_NAME", "FATAL_FLAG", "PED_INVOLVED", "CYC_INVOLVED",
                  "IS_DARK", "SPEED_GE_35", "INTERSECTION", "HIT_AND_RUN", "ANY_HEAVY_VEHICLE", "ANY_LEFT_TURN",
                  "ANY_UNRESTRAINED", "KSI_PERSONS", "GEO_VALID"]
    marts["gold_chicago_crashes_clean.csv"] = clean[clean_cols]
    marts["gold_hotspot_grid.csv"] = hotspot_grid(clean[clean_cols])
    for fname, d in marts.items():
        d.to_csv(out_dir / fname, index=False)
    summary = {"data_mode": manifest.get("mode"), "pulled_utc": manifest.get("pulled_utc"),
               "window": [C.START_DATE, C.END_DATE], "years": int(years),
               "rows": {k: v["rows"] for k, v in manifest.get("tables", {}).items()},
               "crashes_in_window": len(df), "ksi_crashes": int(df["IS_KSI"].sum()),
               "ksi_persons": int(pe["IS_KSI"].sum()), "fatal_crashes": int(df["IS_FATAL"].sum())}
    (out_dir / "pipeline_summary.json").write_text(json.dumps(summary, indent=2, default=str))
    return summary
