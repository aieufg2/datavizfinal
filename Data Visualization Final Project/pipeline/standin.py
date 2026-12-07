"""
OFFLINE STAND-IN generator (development / testing only).
Writes Bronze files with the real Socrata schemas and data traps so the pipeline
and Streamlit app can be tested without network access. Numbers are NOT findings;
stand-in runs write to chicago_visionzero_final/data_standin/, never to data/.

Produces Bronze files with the *same schema and the same data landmines* as
the real Socrata feeds so the whole pipeline can be built and tested without
network access. Numbers produced from this file are NOT findings - every
output is stamped data_mode = "standin" and the deck shows a PREVIEW badge.

    python -m pipeline.standin --crashes 150000
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import config as C

# Chicago address grid: 800 address numbers per mile, origin at State & Madison
ORIGIN_LAT, ORIGIN_LON = 41.8820, -87.6277
MI_LAT, MI_LON = 0.014485, 0.01936

# (street, orientation, grid number, (from, to), posted speed, relative crash weight)
CORRIDORS = [
    ("WESTERN AVE", "NS", -2400, (-11900, 7600), 30, 1.6),
    ("PULASKI RD", "NS", -4000, (-12000, 6300), 30, 1.4),
    ("KEDZIE AVE", "NS", -3200, (-10300, 6300), 30, 1.2),
    ("CICERO AVE", "NS", -4800, (-8700, 6300), 35, 1.3),
    ("ASHLAND AVE", "NS", -1600, (-11900, 7600), 30, 1.3),
    ("HALSTED ST", "NS", -800, (-11900, 3000), 30, 1.1),
    ("DAMEN AVE", "NS", -2000, (-8700, 7600), 30, 0.7),
    ("CALIFORNIA AVE", "NS", -2800, (-6300, 7600), 30, 0.6),
    ("CENTRAL AVE", "NS", -5600, (-6300, 6300), 30, 0.6),
    ("HARLEM AVE", "NS", -7200, (-6300, 7600), 35, 0.6),
    ("STATE ST", "NS", 0, (-11900, 1200), 30, 0.8),
    ("COTTAGE GROVE AVE", "NS", 800, (-13000, -2900), 30, 0.7),
    ("STONY ISLAND AVE", "NS", 1600, (-13000, -5600), 35, 0.9),
    ("LAKE SHORE DR", "NS", 400, (-6700, 5600), 40, 0.8),
    ("NORTH AVE", "EW", 1600, (-7200, 1200), 30, 0.9),
    ("CHICAGO AVE", "EW", 800, (-5600, 600), 30, 0.9),
    ("MADISON ST", "EW", 0, (-5600, 0), 30, 0.6),
    ("ROOSEVELT RD", "EW", -1200, (-5600, 200), 30, 0.7),
    ("CERMAK RD", "EW", -2200, (-5600, 200), 30, 0.6),
    ("47TH ST", "EW", -4700, (-7200, 1200), 30, 0.7),
    ("GARFIELD BLVD", "EW", -5500, (-4800, 1200), 30, 0.6),
    ("63RD ST", "EW", -6300, (-7200, 1600), 30, 0.9),
    ("79TH ST", "EW", -7900, (-7200, 2800), 30, 1.2),
    ("87TH ST", "EW", -8700, (-4800, 3200), 30, 1.0),
    ("95TH ST", "EW", -9500, (-4800, 3200), 30, 0.8),
    ("FULLERTON AVE", "EW", 2400, (-7200, 400), 30, 0.7),
    ("BELMONT AVE", "EW", 3200, (-7200, 600), 30, 0.7),
    ("IRVING PARK RD", "EW", 4000, (-7200, 600), 30, 0.7),
    ("LAWRENCE AVE", "EW", 4800, (-7200, 800), 30, 0.6),
    ("DEVON AVE", "EW", 6400, (-7200, 1200), 30, 0.6),
    ("MILWAUKEE AVE", "EW", 2000, (-4000, -800), 25, 0.8),   # diagonal, approximated
    ("ARCHER AVE", "EW", -3500, (-7200, 0), 35, 0.8),       # diagonal, approximated
]
LOCAL_STREETS = [f"{d} {n} {t}" for d, n, t in [
    ("S", "WOOD", "ST"), ("N", "WOLCOTT", "AVE"), ("S", "RACINE", "AVE"), ("N", "LEAVITT", "ST"),
    ("S", "MORGAN", "ST"), ("N", "HOYNE", "AVE"), ("S", "LOOMIS", "BLVD"), ("N", "OAKLEY", "AVE"),
    ("S", "LAFLIN", "ST"), ("N", "SACRAMENTO", "AVE"), ("S", "PAULINA", "ST"), ("N", "KILDARE", "AVE"),
    ("S", "MAY", "ST"), ("N", "LAWNDALE", "AVE"), ("S", "UNION", "AVE"), ("N", "AVERS", "AVE"),
    ("S", "PRAIRIE", "AVE"), ("N", "KOSTNER", "AVE"), ("S", "INDIANA", "AVE"), ("N", "LARAMIE", "AVE"),
    ("S", "CALUMET", "AVE"), ("N", "LOCKWOOD", "AVE"), ("S", "DREXEL", "BLVD"), ("N", "MENARD", "AVE"),
    ("S", "WABASH", "AVE"), ("N", "AUSTIN", "AVE"), ("W", "AUGUSTA", "BLVD"), ("W", "SCHOOL", "ST"),
    ("W", "OHIO", "ST"), ("W", "ADDISON", "ST"), ("W", "ERIE", "ST"), ("W", "MONTROSE", "AVE"),
    ("W", "HURON", "ST"), ("W", "WILSON", "AVE"), ("W", "VAN BUREN", "ST"), ("W", "BRYN MAWR", "AVE"),
    ("W", "JACKSON", "BLVD"), ("W", "ARMITAGE", "AVE"), ("W", "51ST", "ST"), ("W", "DIVERSEY", "AVE"),
    ("W", "59TH", "ST"), ("W", "WELLINGTON", "AVE"), ("W", "71ST", "ST"), ("W", "CORTLAND", "ST"),
    ("W", "83RD", "ST"), ("W", "WABANSIA", "AVE"), ("E", "75TH", "ST"), ("E", "67TH", "ST"),
]]

CAUSES = {  # label: (base probability, severity log-odds shift)
    "UNABLE TO DETERMINE": (0.360, 0.05),
    "FAILING TO YIELD RIGHT-OF-WAY": (0.110, 0.45),
    "FOLLOWING TOO CLOSELY": (0.100, -0.90),
    "NOT APPLICABLE": (0.052, -0.20),
    "IMPROPER OVERTAKING/PASSING": (0.048, -0.40),
    "FAILING TO REDUCE SPEED TO AVOID CRASH": (0.044, 0.30),
    "IMPROPER BACKING": (0.040, -1.40),
    "IMPROPER LANE USAGE": (0.036, -0.30),
    "DRIVING SKILLS/KNOWLEDGE/EXPERIENCE": (0.036, 0.00),
    "IMPROPER TURNING/NO SIGNAL": (0.032, 0.00),
    "DISREGARDING TRAFFIC SIGNALS": (0.022, 0.95),
    "WEATHER": (0.015, -0.30),
    "OPERATING VEHICLE IN ERRATIC, RECKLESS, CARELESS, NEGLIGENT OR AGGRESSIVE MANNER": (0.012, 0.90),
    "DISREGARDING STOP SIGN": (0.011, 0.55),
    "DISTRACTION - FROM INSIDE VEHICLE": (0.008, 0.20),
    "PHYSICAL CONDITION OF DRIVER": (0.007, 0.80),
    "EQUIPMENT - VEHICLE CONDITION": (0.006, 0.10),
    "UNDER THE INFLUENCE OF ALCOHOL/DRUGS (USE WHEN ARREST IS EFFECTED)": (0.005, 1.20),
    "EXCEEDING AUTHORIZED SPEED LIMIT": (0.005, 1.30),
    "EXCEEDING SAFE SPEED FOR CONDITIONS": (0.005, 1.10),
    "VISION OBSCURED (SIGNS, TREE LIMBS, BUILDINGS, ETC.)": (0.004, 0.20),
    "ROAD CONSTRUCTION/MAINTENANCE": (0.004, -0.10),
    "ROAD ENGINEERING/SURFACE/MARKING DEFECTS": (0.003, 0.30),
    "DISREGARDING OTHER TRAFFIC SIGNS": (0.003, 0.30),
    "TURNING RIGHT ON RED": (0.002, 0.20),
    "CELL PHONE USE OTHER THAN TEXTING": (0.002, 0.20),
    "DISREGARDING ROAD MARKINGS": (0.002, 0.10),
    "EVASIVE ACTION DUE TO ANIMAL, OBJECT, NONMOTORIST": (0.002, 0.10),
    "DISTRACTION - FROM OUTSIDE VEHICLE": (0.002, 0.10),
    "HAD BEEN DRINKING (USE WHEN ARREST IS NOT MADE)": (0.002, 0.90),
    "RELATED TO BUS STOP": (0.001, 0.10),
    "OBSTRUCTED CROSSWALKS": (0.001, 0.40),
    "TEXTING": (0.001, 0.30),
    "DISREGARDING YIELD SIGN": (0.001, 0.30),
    "PASSING STOPPED SCHOOL BUS": (0.0005, 0.30),
    "BICYCLE ADVANCING LEGALLY ON RED LIGHT": (0.0005, 0.20),
    "MOTORCYCLE ADVANCING LEGALLY ON RED LIGHT": (0.0005, 0.40),
    "ANIMAL": (0.0005, -0.50),
    "DISTRACTION - OTHER ELECTRONIC DEVICE": (0.0005, 0.20),
}


def _grid_to_latlon(x, y):
    return ORIGIN_LAT + (np.asarray(y) / 800) * MI_LAT, ORIGIN_LON + (np.asarray(x) / 800) * MI_LON


def _lake_lon(lat):
    """Approximate lakefront: maximum (eastern-most) longitude by latitude."""
    pts_lat = [41.64, 41.73, 41.76, 41.80, 41.85, 41.88, 41.90, 41.92, 41.97, 42.03]
    pts_lon = [-87.525, -87.530, -87.555, -87.580, -87.608, -87.613, -87.620, -87.630, -87.648, -87.668]
    return np.interp(lat, pts_lat, pts_lon)


def _sunset_hour(month):
    return np.array([16.8, 17.4, 18.0, 19.4, 20.0, 20.4, 20.4, 19.9, 19.1, 18.2, 16.6, 16.3])[month - 1]


def _sunrise_hour(month):
    return np.array([7.2, 6.9, 6.2, 6.3, 5.5, 5.2, 5.3, 5.8, 6.4, 7.0, 6.6, 7.1])[month - 1]


def generate(n: int = 120_000, seed: int = 7):
    rng = np.random.default_rng(seed)

    # ---------------- when -------------------------------------------------
    t0 = pd.Timestamp(C.START_DATE)
    span_days = (pd.Timestamp(C.END_DATE) - t0).days + 1
    day = rng.integers(0, span_days, n)
    hour_w = np.array([2.0, 1.6, 1.4, 1.1, 0.9, 1.1, 2.0, 3.8, 5.0, 4.2, 4.1, 4.6,
                       5.2, 5.4, 6.0, 6.8, 7.0, 6.8, 5.6, 4.4, 3.6, 3.2, 2.9, 2.4])
    hour = rng.choice(24, n, p=hour_w / hour_w.sum())
    minute = rng.integers(0, 60, n)
    ts = t0 + pd.to_timedelta(day, "D") + pd.to_timedelta(hour, "h") + pd.to_timedelta(minute, "m")
    month, dow = ts.month.values, ((ts.dayofweek.values + 1) % 7) + 1  # 1 = Sunday (CPD convention)
    hour_f = hour + minute / 60

    # ---------------- where ------------------------------------------------
    on_corr = rng.random(n) < 0.55
    cw = np.array([c[5] for c in CORRIDORS])
    ci = rng.choice(len(CORRIDORS), n, p=cw / cw.sum())
    lat = np.empty(n)
    lon = np.empty(n)
    street = np.empty(n, dtype=object)
    speed = np.empty(n, dtype=float)
    for k, (name, orient, g, (a, b), spd, _) in enumerate(CORRIDORS):
        m = on_corr & (ci == k)
        along = rng.uniform(a, b, m.sum())
        if orient == "NS":
            la, lo = _grid_to_latlon(np.full(m.sum(), g), along)
        else:
            la, lo = _grid_to_latlon(along, np.full(m.sum(), g))
        lat[m], lon[m] = la, lo
        street[m], speed[m] = name, spd
    loc = ~on_corr
    lat[loc] = rng.uniform(41.65, 42.02, loc.sum())
    lon[loc] = rng.uniform(-87.80, -87.53, loc.sum())
    street[loc] = rng.choice(LOCAL_STREETS, loc.sum())
    speed[loc] = rng.choice([20, 25, 30], loc.sum(), p=[0.08, 0.22, 0.70])
    lat += rng.normal(0, 0.0004, n)
    lon += rng.normal(0, 0.0004, n)
    lon = np.minimum(lon, _lake_lon(lat) - 0.002)
    lon = np.maximum(lon, np.where(lat < 41.70, -87.74, -87.80))

    # ---------------- road / control --------------------------------------
    inter = np.where(on_corr, rng.random(n) < 0.42, rng.random(n) < 0.22)
    dev = np.where(
        on_corr & inter, rng.choice(["TRAFFIC SIGNAL", "STOP SIGN/FLASHER", "NO CONTROLS"], n, p=[.72, .12, .16]),
        np.where(on_corr, rng.choice(["NO CONTROLS", "TRAFFIC SIGNAL", "UNKNOWN"], n, p=[.78, .15, .07]),
                 rng.choice(["NO CONTROLS", "STOP SIGN/FLASHER", "TRAFFIC SIGNAL", "UNKNOWN"], n, p=[.58, .30, .05, .07])))
    controlled = np.isin(dev, ["TRAFFIC SIGNAL", "STOP SIGN/FLASHER"])
    cond = np.where(
        controlled, rng.choice(["FUNCTIONING PROPERLY", "NOT FUNCTIONING", "FUNCTIONING IMPROPERLY", "MISSING",
                                "UNKNOWN"], n, p=[.86, .022, .014, .004, .10]),
        np.where(dev == "UNKNOWN", "UNKNOWN", rng.choice(["NO CONTROLS", "UNKNOWN"], n, p=[.93, .07])))
    failed = np.isin(cond, ["NOT FUNCTIONING", "FUNCTIONING IMPROPERLY", "MISSING"])

    # ---------------- environment -----------------------------------------
    winter = np.isin(month, [12, 1, 2])
    weather = np.where(winter, rng.choice(["CLEAR", "SNOW", "CLOUDY/OVERCAST", "RAIN", "UNKNOWN"], n,
                                          p=[.66, .16, .05, .05, .08]),
                       rng.choice(["CLEAR", "RAIN", "CLOUDY/OVERCAST", "UNKNOWN", "FOG/SMOKE/HAZE"], n,
                                  p=[.80, .10, .03, .065, .005]))
    surface = np.where(weather == "SNOW", rng.choice(["SNOW OR SLUSH", "ICE", "WET"], n, p=[.6, .2, .2]),
                       np.where(weather == "RAIN", "WET", rng.choice(["DRY", "UNKNOWN"], n, p=[.93, .07])))
    ss, sr = _sunset_hour(month), _sunrise_hour(month)
    dark = (hour_f > ss + 0.5) | (hour_f < sr - 0.5)
    dusk = (hour_f >= ss - 0.5) & (hour_f <= ss + 0.5)
    dawn = (hour_f >= sr - 0.5) & (hour_f <= sr + 0.5)
    light = np.where(dusk, "DUSK", np.where(dawn, "DAWN", np.where(
        dark, np.where(rng.random(n) < 0.88, "DARKNESS, LIGHTED ROAD", "DARKNESS"), "DAYLIGHT")))
    light = np.where(rng.random(n) < 0.035, "UNKNOWN", light)          # landmine: imputable

    # ---------------- vulnerable road users -------------------------------
    evening = (hour >= 16) & (hour <= 20)
    p_ped = 0.030 * np.where(inter, 1.6, 0.8) * np.where(dark | dusk, 1.6, 1.0) * np.where(evening, 1.3, 1.0)
    p_cyc = 0.020 * np.where(np.isin(month, [5, 6, 7, 8, 9]), 1.9, 0.5) * np.where(on_corr, 1.2, 0.9)
    r = rng.random(n)
    ped = r < p_ped
    cyc = (~ped) & (r < p_ped + p_cyc)
    vru = ped | cyc

    # ---------------- causes ----------------------------------------------
    labels = list(CAUSES)
    probs = np.array([CAUSES[c][0] for c in labels])
    probs = probs / probs.sum()
    cause = rng.choice(labels, n, p=probs)
    vru_probs = probs.copy()
    for lab, mult in [("FAILING TO YIELD RIGHT-OF-WAY", 3.0), ("DISREGARDING TRAFFIC SIGNALS", 1.8),
                      ("FOLLOWING TOO CLOSELY", 0.1), ("IMPROPER BACKING", 0.6), ("TURNING RIGHT ON RED", 3)]:
        vru_probs[labels.index(lab)] *= mult
    vru_probs /= vru_probs.sum()
    cause[vru] = rng.choice(labels, vru.sum(), p=vru_probs)
    cause[failed & (rng.random(n) < 0.25)] = "DISREGARDING TRAFFIC SIGNALS"
    shift = np.array([CAUSES[c][1] for c in cause])

    # ---------------- crash type / units / hit & run ----------------------
    veh_types = ["REAR END", "TURNING", "PARKED MOTOR VEHICLE", "ANGLE", "SIDESWIPE SAME DIRECTION",
                 "FIXED OBJECT", "SIDESWIPE OPPOSITE DIRECTION", "HEAD ON", "REAR TO FRONT"]
    first = rng.choice(veh_types, n, p=[.24, .16, .19, .13, .17, .05, .02, .02, .02])
    first[cause == "FOLLOWING TOO CLOSELY"] = "REAR END"
    first[ped] = "PEDESTRIAN"
    first[cyc] = "PEDALCYCLIST"
    parked = first == "PARKED MOTOR VEHICLE"
    units = np.where(vru, 2, rng.choice([1, 2, 3, 4], n, p=[.06, .82, .10, .02]))
    hnr = rng.random(n) < (0.22 + 0.30 * parked + 0.06 * dark)

    # ---------------- severity (data-generating process) ------------------
    sp_eff = np.select([speed <= 20, speed == 25, speed == 30, speed == 35], [-0.35, -0.15, 0.0, 0.45], 0.75)
    logit = (-4.85 + sp_eff + 2.05 * ped + 1.45 * cyc + 0.40 * (dark & ~vru) + 0.75 * (dark & vru)
             + 0.45 * failed + 0.25 * inter + shift + 0.55 * (first == "HEAD ON") + 0.35 * (first == "ANGLE")
             - 1.2 * parked - 0.25 * (weather == "SNOW") + rng.normal(0, 0.25, n))
    ksi = rng.random(n) < 1 / (1 + np.exp(-logit))
    fatal = ksi & (rng.random(n) < (0.045 + 0.06 * ped + 0.05 * (speed >= 35) + 0.04 * dark))
    incap = np.where(ksi, rng.choice([1, 1, 1, 2, 3], n), 0) - fatal.astype(int)
    incap = np.maximum(incap, 0) + np.where(ksi & ~fatal & (incap == 0), 1, 0)
    nonincap = np.where(rng.random(n) < 0.10 + 0.3 * vru, rng.choice([1, 1, 2], n), 0)
    reported = np.where(rng.random(n) < 0.07, 1, 0)
    inj_total = fatal.astype(int) + incap + nonincap + reported
    most = np.where(fatal, "FATAL", np.where(incap > 0, "INCAPACITATING INJURY", np.where(
        nonincap > 0, "NONINCAPACITATING INJURY", np.where(reported > 0, "REPORTED, NOT EVIDENT",
                                                           "NO INDICATION OF INJURY"))))

    ids = np.array([f"{x:032x}" for x in rng.integers(0, 2**62, n)])
    crashes = pd.DataFrame({
        "CRASH_RECORD_ID": ids,
        "CRASH_DATE": ts.strftime("%Y-%m-%dT%H:%M:00.000"),
        "POSTED_SPEED_LIMIT": speed.astype(int),
        "TRAFFIC_CONTROL_DEVICE": dev, "DEVICE_CONDITION": cond,
        "WEATHER_CONDITION": weather, "LIGHTING_CONDITION": light, "FIRST_CRASH_TYPE": first,
        "TRAFFICWAY_TYPE": np.where(on_corr, rng.choice(["NOT DIVIDED", "DIVIDED - W/MEDIAN (NOT RAISED)",
                                                         "FOUR WAY"], n), "NOT DIVIDED"),
        "ROADWAY_SURFACE_COND": surface,
        "ROAD_DEFECT": rng.choice(["NO DEFECTS", "UNKNOWN", "RUT, HOLES", "WORN SURFACE"], n, p=[.80, .17, .02, .01]),
        "INTERSECTION_RELATED_I": np.where(inter, "Y", ""),
        "HIT_AND_RUN_I": np.where(hnr, "Y", ""),
        "PRIM_CONTRIBUTORY_CAUSE": cause,
        "SEC_CONTRIBUTORY_CAUSE": rng.choice(["NOT APPLICABLE", "UNABLE TO DETERMINE", "FOLLOWING TOO CLOSELY"],
                                             n, p=[.45, .45, .10]),
        "STREET_NO": rng.integers(1, 13000, n),
        "STREET_DIRECTION": rng.choice(["N", "S", "E", "W"], n),
        "STREET_NAME": street, "NUM_UNITS": units, "MOST_SEVERE_INJURY": most,
        "INJURIES_TOTAL": inj_total, "INJURIES_FATAL": fatal.astype(int),
        "INJURIES_INCAPACITATING": incap, "INJURIES_NON_INCAPACITATING": nonincap,
        "CRASH_HOUR": hour, "CRASH_DAY_OF_WEEK": dow, "CRASH_MONTH": month,
        "LATITUDE": lat.round(6), "LONGITUDE": lon.round(6),
    }).astype("string")
    crashes["TRAFFICWAY_TYPE"] = crashes["TRAFFICWAY_TYPE"]

    # ---------------- landmines -------------------------------------------
    m = rng.random(n) < 0.007
    crashes.loc[m, ["LATITUDE", "LONGITUDE"]] = pd.NA                  # missing geocode
    m = rng.random(n) < 0.0006
    crashes.loc[m, ["LATITUDE", "LONGITUDE"]] = "0"                    # null island
    m = rng.random(n) < 0.008
    crashes.loc[m, "POSTED_SPEED_LIMIT"] = rng.choice(["0", "3", "99", "32", "1", "9", "24"], m.sum())
    m = rng.random(n) < 0.002
    crashes.loc[m, ["INJURIES_TOTAL", "INJURIES_FATAL", "INJURIES_INCAPACITATING"]] = pd.NA
    dup = crashes.sample(frac=0.002, random_state=seed)                # duplicate submissions
    crashes = pd.concat([crashes, dup], ignore_index=True)

    # ---------------- people ----------------------------------------------
    rows = []
    unit_n = units.astype(int)
    occ = rng.poisson(0.35, n)
    for kind, count in [("DRIVER", np.where(vru, 1, unit_n) - parked.astype(int)), ("PASSENGER", occ)]:
        count = np.maximum(count, 0 if kind == "PASSENGER" else 1)
        rep = np.repeat(np.arange(n), count)
        rows.append(pd.DataFrame({"i": rep, "PERSON_TYPE": kind}))
    rows.append(pd.DataFrame({"i": np.where(ped)[0], "PERSON_TYPE": "PEDESTRIAN"}))
    rows.append(pd.DataFrame({"i": np.where(cyc)[0], "PERSON_TYPE": "BICYCLE"}))
    p = pd.concat(rows, ignore_index=True)
    p["INJURY_CLASSIFICATION"] = "NO INDICATION OF INJURY"
    # allocate the crash's worst injury to the VRU (if any) or to the driver
    worst = pd.Series(most).iloc[p["i"]].values
    is_vru = p["PERSON_TYPE"].isin(["PEDESTRIAN", "BICYCLE"]).values
    first_driver = (p["PERSON_TYPE"] == "DRIVER").values & ~pd.Series(p["i"]).duplicated().values
    target = np.where(vru[p["i"]], is_vru, first_driver & ~vru[p["i"]])
    p.loc[target, "INJURY_CLASSIFICATION"] = worst[target]
    extra = (~target) & (incap[p["i"]] > 1) & (rng.random(len(p)) < 0.6)
    p.loc[extra, "INJURY_CLASSIFICATION"] = "INCAPACITATING INJURY"
    p["PERSON_ID"] = ["O" + str(k) if t == "PASSENGER" else ("P" if v else "D") + str(k)
                      for k, (t, v) in enumerate(zip(p["PERSON_TYPE"], is_vru))]
    p["CRASH_RECORD_ID"] = ids[p["i"]]
    p["VEHICLE_ID"] = np.where(is_vru, "", rng.integers(1, 10**7, len(p)).astype(str))
    p["CRASH_DATE"] = crashes["CRASH_DATE"].iloc[p["i"]].values
    p["SEX"] = rng.choice(["M", "F", "X", ""], len(p), p=[.55, .38, .04, .03])
    age = rng.normal(39, 15, len(p)).clip(5, 95).round()
    age[rng.random(len(p)) < 0.25] = np.nan                             # missing age
    bad = rng.random(len(p)) < 0.004
    age[bad] = rng.choice([-1, 0, 0, 120, 150], bad.sum())              # impossible ages
    p["AGE"] = pd.Series(age).astype("Int64").astype("string")
    drv = p["PERSON_TYPE"] == "DRIVER"
    p["DRIVER_ACTION"] = np.where(drv, rng.choice(["NONE", "UNKNOWN", "FAILED TO YIELD", "OTHER",
                                                   "FOLLOWED TOO CLOSELY", "IMPROPER BACKING"], len(p),
                                                  p=[.32, .26, .12, .14, .10, .06]), "")
    p["DRIVER_VISION"] = np.where(drv, rng.choice(["UNKNOWN", "NOT OBSCURED", "OTHER", "PARKED VEHICLES",
                                                   "WINDSHIELD (WATER/ICE)"], len(p),
                                                  p=[.50, .44, .03, .02, .01]), "")
    p["PHYSICAL_CONDITION"] = np.where(drv | is_vru, rng.choice(["NORMAL", "UNKNOWN", "IMPAIRED - ALCOHOL",
                                                                 "EMOTIONAL", "FATIGUED/ASLEEP"], len(p),
                                                                p=[.62, .34, .015, .015, .01]), "")
    occ = p["PERSON_TYPE"].isin(["DRIVER", "PASSENGER"]).values
    belt = rng.choice(["SAFETY BELT USED", "USAGE UNKNOWN", "SAFETY BELT NOT USED", "NONE PRESENT"], len(p), p=[.62, .30, .03, .05])
    p["SAFETY_EQUIPMENT"] = np.where(occ, belt, np.where(p["PERSON_TYPE"] == "BICYCLE",
                                     rng.choice(["HELMET NOT USED", "BICYCLE HELMET (PEDACYCLIST INVOLVED ONLY)", "USAGE UNKNOWN"], len(p), p=[.5, .2, .3]), "NONE PRESENT"))
    # unrestrained occupants are far more likely to be the seriously injured person
    unb = occ & np.isin(p["SAFETY_EQUIPMENT"], ["SAFETY BELT NOT USED", "NONE PRESENT"])
    up = unb & (rng.random(len(p)) < 0.10) & (p["INJURY_CLASSIFICATION"] == "NO INDICATION OF INJURY")
    p.loc[up, "INJURY_CLASSIFICATION"] = "INCAPACITATING INJURY"
    p["AIRBAG_DEPLOYED"] = np.where(occ, rng.choice(["DID NOT DEPLOY", "NOT APPLICABLE", "DEPLOYMENT UNKNOWN", "DEPLOYED, FRONT", "DEPLOYED, COMBINATION"], len(p), p=[.55, .2, .12, .08, .05]), "NOT APPLICABLE")
    people = p.drop(columns="i").astype("string").reindex(columns=C.PEOPLE_COLS)

    # ---------------- vehicles --------------------------------------------
    vrep = np.repeat(np.arange(n), unit_n)
    v = pd.DataFrame({"i": vrep})
    v["CRASH_UNIT_ID"] = np.arange(len(v)).astype(str)
    v["CRASH_RECORD_ID"] = ids[vrep]
    v["CRASH_DATE"] = crashes["CRASH_DATE"].iloc[vrep].values
    unit_no = v.groupby("i").cumcount().values
    v["UNIT_TYPE"] = np.where(ped[vrep] & (unit_no == 1), "PEDESTRIAN",
                              np.where(cyc[vrep] & (unit_no == 1), "BICYCLE",
                                       np.where(parked[vrep] & (unit_no == 1), "PARKED", "DRIVER")))
    v["VEHICLE_ID"] = rng.integers(1, 10**7, len(v)).astype(str)
    v["VEHICLE_DEFECT"] = rng.choice(["NONE", "UNKNOWN", "BRAKES", "OTHER", "TIRES", "STEERING"], len(v),
                                     p=[.52, .41, .02, .03, .01, .01])
    v["VEHICLE_TYPE"] = rng.choice(["PASSENGER", "SPORT UTILITY VEHICLE (SUV)", "PICKUP", "VAN/MINI-VAN",
                                    "TRUCK - SINGLE UNIT", "BUS", "UNKNOWN/NA", "OTHER"], len(v),
                                   p=[.55, .20, .06, .05, .03, .02, .06, .03])
    v["MANEUVER"] = rng.choice(["STRAIGHT AHEAD", "PARKED", "TURNING LEFT", "SLOW/STOP IN TRAFFIC",
                                "TURNING RIGHT", "BACKING", "UNKNOWN/NA", "CHANGING LANES"], len(v),
                               p=[.42, .12, .09, .12, .06, .05, .09, .05])
    v["FIRST_CONTACT_POINT"] = rng.choice(["FRONT", "REAR", "SIDE-LEFT", "SIDE-RIGHT", "FRONT-LEFT-CORNER", "UNKNOWN"], len(v), p=[.3, .25, .12, .12, .11, .10])
    vehicles = v.drop(columns="i").astype("string").reindex(columns=C.VEHICLE_COLS)
    return crashes.reindex(columns=C.CRASH_COLS), people, vehicles


def run(n: int = 150_000, seed: int = 7) -> dict:
    C.BRONZE.mkdir(parents=True, exist_ok=True)
    crashes, people, vehicles = generate(n, seed)
    for name, df in [("crashes", crashes), ("people", people), ("vehicles", vehicles)]:  # noqa
        df.to_csv(C.BRONZE / f"{name}.csv", index=False)
    manifest = {"mode": "standin", "tables": {k: {"rows": len(d), "origin": "standin"} for k, d in [("crashes", crashes), ("vehicles", vehicles), ("people", people)]}, "pulled_utc": datetime.now(timezone.utc).isoformat(),
                "window": [C.START_DATE, C.END_DATE], "seed": seed,
                "datasets": {k: {"id": C.DATASETS[k]["id"], "rows": len(d)}
                             for k, d in [("crashes", crashes), ("people", people), ("vehicles", vehicles)]}}
    (C.BRONZE / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--crashes", type=int, default=150_000)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    print(run(a.crashes, a.seed))
