"""
SILVER: type casting, hygiene, relational resolution and feature engineering.

Every rule is logged (rows touched) to reports/transform_log.json so the
"before vs after" hygiene slide can be generated, not typed.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import config as C

LOG: list[dict] = []


def log(table, step, n, rule):
    LOG.append({"table": table, "step": step, "rows_affected": int(n), "rule": rule})


def up(s):
    """Upper-case and trim categorical text. ID columns are never modified (Tableau joins on them)."""
    return s.astype("string").str.strip().str.upper()


def parse_dates(s: pd.Series) -> pd.Series:
    """Socrata API returns ISO timestamps; portal CSV exports use 'MM/DD/YYYY HH:MM:SS AM'."""
    d = pd.to_datetime(s, format="ISO8601", errors="coerce")
    miss = d.isna() & s.notna()
    if miss.any():
        d[miss] = pd.to_datetime(s[miss], format="%m/%d/%Y %I:%M:%S %p", errors="coerce")
    return d


def num(s):
    return pd.to_numeric(s, errors="coerce").astype("float64")


# ---------------------------------------------------------------------------
def clean_crashes(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    for c in df.columns:
        df[c] = df[c].astype("string").str.strip() if c.endswith("_ID") else up(df[c])
    n0 = len(df)
    df = df.drop_duplicates("CRASH_RECORD_ID")
    log("crashes", "Deduplicate", n0 - len(df), "Repeated CRASH_RECORD_ID removed (amended reports)")

    df["CRASH_DATE"] = parse_dates(raw.loc[df.index, "CRASH_DATE"])
    out = df["CRASH_DATE"].isna() | ~df["CRASH_DATE"].between(C.START_DATE, f"{C.END_DATE} 23:59:59")
    log("crashes", "Analysis window", out.sum(), f"Outside {C.START_DATE}..{C.END_DATE} or unparseable date")
    df = df[~out].copy()
    for c in ["POSTED_SPEED_LIMIT", "NUM_UNITS", "INJURIES_TOTAL", "INJURIES_FATAL", "INJURIES_INCAPACITATING",
              "LATITUDE", "LONGITUDE"]:
        df[c] = num(df[c])

    lat, lon = df["LATITUDE"], df["LONGITUDE"]
    bad = lat.isna() | lon.isna() | ~lat.between(C.LAT_MIN, C.LAT_MAX) | ~lon.between(C.LON_MIN, C.LON_MAX)
    df.loc[bad, ["LATITUDE", "LONGITUDE"]] = np.nan
    df["GEO_VALID"] = ~bad
    log("crashes", "Geocode audit", bad.sum(), "Missing, null-island (0,0) or out-of-city coordinates nulled and flagged")

    s = df["POSTED_SPEED_LIMIT"]
    legal = np.array(C.LEGAL_SPEEDS, float)
    sv = s.fillna(-99).to_numpy()
    near = legal[np.abs(sv[:, None] - legal).argmin(1)]
    ok = np.abs(sv - near) <= 2
    df["POSTED_SPEED_LIMIT"] = np.where(ok, near, np.nan)
    mode = df.groupby("STREET_NAME")["POSTED_SPEED_LIMIT"].agg(lambda x: x.mode().iloc[0] if x.notna().any() else np.nan)
    need = df["POSTED_SPEED_LIMIT"].isna()
    df.loc[need, "POSTED_SPEED_LIMIT"] = df.loc[need, "STREET_NAME"].map(mode)
    df["POSTED_SPEED_LIMIT"] = df["POSTED_SPEED_LIMIT"].fillna(30)
    log("crashes", "Posted speed", (~ok).sum(), "Snap within ±2 mph of a legal limit, else street mode, else 30 mph")

    df["YEAR"] = df["CRASH_DATE"].dt.year
    df["MONTH"] = df["CRASH_DATE"].dt.month
    df["HOUR"] = df["CRASH_DATE"].dt.hour
    df["DOW"] = df["CRASH_DATE"].dt.day_name().str[:3]
    df["IS_DARK"] = df["LIGHTING_CONDITION"].isin(C.DARK)
    df["INTERSECTION"] = df["INTERSECTION_RELATED_I"].eq("Y").fillna(False)
    df["HIT_AND_RUN"] = df["HIT_AND_RUN_I"].eq("Y").fillna(False)
    df["SPEED_GE_35"] = df["POSTED_SPEED_LIMIT"] >= 35
    df["WET_SURFACE"] = df["ROADWAY_SURFACE_COND"].isin(["WET", "SNOW OR SLUSH", "ICE"]).fillna(False)
    df["SIGNALIZED"] = df["TRAFFIC_CONTROL_DEVICE"].eq("TRAFFIC SIGNAL").fillna(False)
    df["NO_CONTROL"] = df["TRAFFIC_CONTROL_DEVICE"].eq("NO CONTROLS").fillna(False)
    cause = df["PRIM_CONTRIBUTORY_CAUSE"].fillna("UNABLE TO DETERMINE")
    df["PRIM_CAUSE_CLEAN"] = (cause.str.replace(r"\s*\(.*?\)", "", regex=True).str.replace("-", " ", regex=False)
                              .str.replace(r"\s+", " ", regex=True).str.strip())
    log("crashes", "Cause cleaning", cause.nunique(), f"{cause.nunique()} raw cause labels normalised (punctuation, parentheticals)")

    street = df["STREET_NAME"].fillna("").str.replace(r"\s+", " ", regex=True)
    plan = {k: name for name, k, *_ in C.CORRIDOR_PLAN}
    df["CORRIDOR_NAME"] = street.map(plan).fillna("Other / non-corridor")
    log("crashes", "Corridor snapping", (df["CORRIDOR_NAME"] != "Other / non-corridor").sum(),
        "Crashes matched to the 12 priority arterials by STREET_NAME")
    return df


def clean_people(raw: pd.DataFrame, ids: pd.Index) -> pd.DataFrame:
    p = raw.copy()
    for c in p.columns:
        p[c] = p[c].astype("string").str.strip() if c.endswith("_ID") else up(p[c])
    n0 = len(p)
    p = p.drop_duplicates("PERSON_ID")
    p = p[p["CRASH_RECORD_ID"].isin(ids)]
    log("people", "Relational resolution", n0 - len(p), "Duplicate people or people without a crash in the window removed")
    p["ROAD_USER"] = p["PERSON_TYPE"].map({"DRIVER": "Driver", "PASSENGER": "Passenger", "PEDESTRIAN": "Pedestrian",
                                           "BICYCLE": "Cyclist"}).fillna("Other")
    p["IS_KSI"] = p["INJURY_CLASSIFICATION"].isin(C.KSI_CLASSES)
    p["IS_FATAL"] = p["INJURY_CLASSIFICATION"].eq("FATAL").fillna(False)
    se, ab = p["SAFETY_EQUIPMENT"].fillna(""), p["AIRBAG_DEPLOYED"].fillna("")
    occ = p["ROAD_USER"].isin(["Driver", "Passenger"])
    belted = se.str.contains("BELT USED|CHILD RESTRAINT USED|CHILD RESTRAINT - ", regex=True) & ~se.str.contains("NOT USED")
    unres = se.str.contains("NOT USED|NONE PRESENT|IMPROPERLY", regex=True)
    deployed = ab.str.startswith("DEPLOYED")
    p["PROTECTION"] = np.select(
        [occ & belted & deployed, occ & belted, occ & unres, occ, p["ROAD_USER"].isin(["Pedestrian", "Cyclist"])],
        ["Belted + airbag deployed", "Belted", "Unrestrained", "Occupant, restraint unknown", "Unprotected (ped / cyclist)"],
        "Other")
    p["UNRESTRAINED"] = occ & unres
    p["IMPAIRED"] = p["PHYSICAL_CONDITION"].fillna("").str.contains("IMPAIRED|HAD BEEN DRINKING", regex=True)
    log("people", "Restraint taxonomy", (p["PROTECTION"] == "Occupant, restraint unknown").sum(),
        "Occupants with unknown restraint kept as an explicit category")
    return p


def clean_vehicles(raw: pd.DataFrame, ids: pd.Index) -> pd.DataFrame:
    v = raw.copy()
    for c in v.columns:
        v[c] = v[c].astype("string").str.strip() if c.endswith("_ID") else up(v[c])
    n0 = len(v)
    v = v.drop_duplicates("CRASH_UNIT_ID")
    v = v[v["CRASH_RECORD_ID"].isin(ids)]
    log("vehicles", "Relational resolution", n0 - len(v), "Duplicate units or units without a crash in the window removed")
    v["IS_MOTOR"] = v["UNIT_TYPE"].isin(["DRIVER", "DRIVERLESS", "PARKED", "DISABLED VEHICLE"])
    v["VEHICLE_TIER"] = v["VEHICLE_TYPE"].map(C.VEHICLE_TIER).fillna("Other / unknown")
    v.loc[~v["IS_MOTOR"], "VEHICLE_TIER"] = "Non-motor unit"
    m = v["MANEUVER"].fillna("UNKNOWN/NA")
    v["MANEUVER_GROUP"] = np.select(
        [m.eq("STRAIGHT AHEAD"), m.str.startswith("TURNING LEFT"), m.str.startswith("TURNING RIGHT"),
         m.isin(["SLOW/STOP IN TRAFFIC", "SLOW/STOP - LOAD/UNLOAD"]), m.eq("BACKING"),
         m.str.contains("PASSING|CHANGING LANES|MERGING", regex=True), m.str.contains("PARKED")],
        ["Straight ahead", "Left turn", "Right turn", "Slowing / stopped", "Backing", "Lane change / passing", "Parked"],
        "Other / unknown")
    return v


def crash_features(cr: pd.DataFrame, pe: pd.DataFrame, ve: pd.DataFrame) -> pd.DataFrame:
    """Roll person and vehicle facts up to the crash (the Movement Feature Store)."""
    pf = pe.assign(PED=pe["ROAD_USER"].eq("Pedestrian"), CYC=pe["ROAD_USER"].eq("Cyclist")).groupby("CRASH_RECORD_ID").agg(
        KSI_PERSONS=("IS_KSI", "sum"), FATAL_PERSONS=("IS_FATAL", "sum"), ANY_UNRESTRAINED=("UNRESTRAINED", "max"),
        ANY_IMPAIRED=("IMPAIRED", "max"), PED_PERSON=("PED", "max"), CYC_PERSON=("CYC", "max"))
    mv = ve[ve["IS_MOTOR"]]
    vf = mv.assign(HEAVY=mv["VEHICLE_TIER"].isin(C.HEAVY_TIERS), LEFT=mv["MANEUVER_GROUP"].eq("Left turn")).groupby(
        "CRASH_RECORD_ID").agg(MOTOR_UNITS=("CRASH_UNIT_ID", "size"), ANY_HEAVY_VEHICLE=("HEAVY", "max"),
                               ANY_LEFT_TURN=("LEFT", "max"))
    df = cr.merge(pf, left_on="CRASH_RECORD_ID", right_index=True, how="left").merge(
        vf, left_on="CRASH_RECORD_ID", right_index=True, how="left")
    for c in ["KSI_PERSONS", "FATAL_PERSONS", "MOTOR_UNITS"]:
        df[c] = df[c].fillna(0).astype(int)
    for c in ["ANY_UNRESTRAINED", "ANY_IMPAIRED", "PED_PERSON", "CYC_PERSON", "ANY_HEAVY_VEHICLE", "ANY_LEFT_TURN"]:
        df[c] = df[c].fillna(False).astype(bool)
    df["PED_INVOLVED"] = df["PED_PERSON"] | df["FIRST_CRASH_TYPE"].eq("PEDESTRIAN").fillna(False)
    df["CYC_INVOLVED"] = df["CYC_PERSON"] | df["FIRST_CRASH_TYPE"].eq("PEDALCYCLIST").fillna(False)
    df["VRU"] = df["PED_INVOLVED"] | df["CYC_INVOLVED"]
    sev = df["MOST_SEVERE_INJURY"].isin(C.KSI_CLASSES)
    cnt = (df["INJURIES_FATAL"].fillna(0) + df["INJURIES_INCAPACITATING"].fillna(0)) > 0
    df["IS_KSI"] = sev | cnt | (df["KSI_PERSONS"] > 0)
    df["IS_FATAL"] = df["MOST_SEVERE_INJURY"].eq("FATAL").fillna(False) | (df["INJURIES_FATAL"].fillna(0) > 0) | (df["FATAL_PERSONS"] > 0)
    df["IS_INJURY"] = (df["INJURIES_TOTAL"].fillna(0) > 0) | df["IS_KSI"]
    log("crashes", "Cross-table severity", ((df["KSI_PERSONS"] > 0) & ~(sev | cnt)).sum(),
        "KSI flag back-filled from the People table where crash-level counts were missing")
    return df


def run():
    C.SILVER.mkdir(parents=True, exist_ok=True)
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    LOG.clear()
    raw = {k: pd.read_csv(C.BRONZE / f"{k}.csv", dtype="string", low_memory=False)
           for k in ["crashes", "vehicles", "people"]}
    cr = clean_crashes(raw["crashes"])
    ids = pd.Index(cr["CRASH_RECORD_ID"])
    pe = clean_people(raw["people"], ids)
    ve = clean_vehicles(raw["vehicles"], ids)
    df = crash_features(cr, pe, ve)
    (C.REPORTS / "transform_log.json").write_text(json.dumps(LOG, indent=2))
    return raw, df, pe, ve
