"""
Chicago Vision Zero, Tri-Dataset Pipeline: central configuration.

Every assumption that drives a number in the deck, Tableau or Streamlit lives here.
"""
import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]                       # project folder
RAW_DIRS = [ROOT / "data_raw", ROOT / "Tableau Data Engineering Code"]   # where CSV exports are looked for
WORK = Path(os.environ.get("VZ_WORKDIR", ROOT / "pipeline_work"))       # bronze / silver scratch
BRONZE, SILVER = WORK / "bronze", WORK / "silver"
GOLD = ROOT / "chicago_visionzero_final" / "data"                # Tableau + Streamlit read from here
GOLD_STANDIN = ROOT / "chicago_visionzero_final" / "data_standin"  # stand-in runs never touch GOLD
REPORTS = ROOT / "chicago_visionzero_final" / "reports"

# ---------------------------------------------------------------------------
# Sources: City of Chicago Data Portal (Socrata SODA API)
# ---------------------------------------------------------------------------
SOCRATA = "https://data.cityofchicago.org"
DATASETS = {
    "crashes":  {"id": "85ca-t3if", "file_glob": "*Crashes*-*Crashes*.csv"},
    "vehicles": {"id": "68nd-jvt3", "file_glob": "*Crashes*-*Vehicles*.csv"},
    "people":   {"id": "u6pd-qa9d", "file_glob": "*Crashes*-*People*.csv"},
}
START_DATE, END_DATE = "2018-01-01", "2025-12-31"   # matches the deck: 2018-2025
PAGE_SIZE = 50_000
APP_TOKEN_ENV = "SOCRATA_APP_TOKEN"

CRASH_COLS = ["CRASH_RECORD_ID", "CRASH_DATE", "POSTED_SPEED_LIMIT", "TRAFFIC_CONTROL_DEVICE", "DEVICE_CONDITION",
              "WEATHER_CONDITION", "LIGHTING_CONDITION", "FIRST_CRASH_TYPE", "TRAFFICWAY_TYPE",
              "ROADWAY_SURFACE_COND", "INTERSECTION_RELATED_I", "HIT_AND_RUN_I", "PRIM_CONTRIBUTORY_CAUSE",
              "STREET_NAME", "NUM_UNITS", "MOST_SEVERE_INJURY", "INJURIES_TOTAL", "INJURIES_FATAL",
              "INJURIES_INCAPACITATING", "CRASH_HOUR", "CRASH_DAY_OF_WEEK", "CRASH_MONTH", "LATITUDE", "LONGITUDE"]
VEHICLE_COLS = ["CRASH_UNIT_ID", "CRASH_RECORD_ID", "CRASH_DATE", "UNIT_TYPE", "VEHICLE_ID", "VEHICLE_TYPE",
                "VEHICLE_DEFECT", "MANEUVER", "FIRST_CONTACT_POINT"]
PEOPLE_COLS = ["PERSON_ID", "PERSON_TYPE", "CRASH_RECORD_ID", "VEHICLE_ID", "CRASH_DATE", "SEX", "AGE",
               "SAFETY_EQUIPMENT", "AIRBAG_DEPLOYED", "INJURY_CLASSIFICATION", "PHYSICAL_CONDITION"]

# ---------------------------------------------------------------------------
# Quality rules
# ---------------------------------------------------------------------------
LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = 41.64, 42.03, -87.95, -87.52
LEGAL_SPEEDS = [15, 20, 25, 30, 35, 40, 45, 55]
KSI_CLASSES = {"FATAL", "INCAPACITATING INJURY"}     # Killed or Severely Injured
DARK = ("DARKNESS", "DARKNESS, LIGHTED ROAD", "DUSK", "DAWN")

# Vehicle "mass tier" used on slide 5
VEHICLE_TIER = {
    "PASSENGER": "Passenger car",
    "SPORT UTILITY VEHICLE (SUV)": "SUV",
    "PICKUP": "Pickup truck",
    "VAN/MINI-VAN": "Van / minivan",
    "TRUCK - SINGLE UNIT": "Commercial truck",
    "TRACTOR W/ SEMI-TRAILER": "Commercial truck",
    "TRACTOR W/O SEMI-TRAILER": "Commercial truck",
    "SINGLE UNIT TRUCK WITH TRAILER": "Commercial truck",
    "BUS OVER 15 PASS.": "Bus",
    "BUS UP TO 15 PASS.": "Bus",
    "MOTORCYCLE (OVER 150CC)": "Motorcycle / moped",
    "MOPED OR MOTORIZED BICYCLE": "Motorcycle / moped",
}
HEAVY_TIERS = {"SUV", "Pickup truck", "Commercial truck", "Bus"}

# ---------------------------------------------------------------------------
# Corridor capital-allocation plan (planning inputs, not data)
# STREET_KEY matches Socrata STREET_NAME. CRF = crash-reduction factor applied to
# severe crashes (FHWA Proven Safety Countermeasures ranges; verify in the CMF
# Clearinghouse). CapEx comes from the team's planning estimates.
# ---------------------------------------------------------------------------
CORRIDOR_PLAN = [
    # name, street key, type, intervention, capex $M, CRF
    ("Western Ave (Howard to 119th)", "WESTERN AVE", "North-South Arterial", "Protected Bike Lane + Signal Retiming", 4.2, 0.30),
    ("Pulaski Rd (Devon to 115th)", "PULASKI RD", "West Side Arterial", "High-Vis Lighting + Road Diet", 3.6, 0.30),
    ("Ashland Ave (Irving Park to 95th)", "ASHLAND AVE", "Central Arterial", "LPI Signals + Protected Bike Lane", 3.9, 0.30),
    ("Kedzie Ave (Bryn Mawr to 115th)", "KEDZIE AVE", "Neighborhood Arterial", "Protected Bike Lane + Curb Extensions", 3.1, 0.30),
    ("Cicero Ave (Montrose to 87th)", "CICERO AVE", "Commercial Corridor", "Automated Speed Cam + LED Lighting", 2.8, 0.30),
    ("Halsted St (Grace to 127th)", "HALSTED ST", "Commercial/Transit", "LPI Signals + Bus/Bike Priority", 3.2, 0.29),
    ("Archer Ave (State to Harlem)", "ARCHER AVE", "Southwest Diagonal", "High-Vis Lighting + Median Refuge", 2.4, 0.30),
    ("Milwaukee Ave (Division to Elston)", "MILWAUKEE AVE", "High-VRU Diagonal", "Concrete-Protected Bikeway", 2.7, 0.36),
    ("79th St (South Shore to Cicero)", "79TH ST", "South Side Arterial", "LED Lighting + Speed Enforcement", 2.5, 0.29),
    ("North Ave (Lake Shore to Austin)", "NORTH AVE", "East-West Arterial", "Signal Coordination + Crosswalks", 2.2, 0.27),
    ("Roosevelt Rd (Michigan to Austin)", "ROOSEVELT RD", "Near West Arterial", "LPI Signals + Turn Calming", 2.0, 0.26),
    ("Belmont Ave (Lake Shore to Harlem)", "BELMONT AVE", "North Side Corridor", "Protected Bike Lane + Daylight Curb", 2.1, 0.30),
]
# Economic value per severe crash avoided (FHWA comprehensive costs, 2024$):
# fatal (K) crash $15,988,000 (FHWA, Oct 2025). Serious-injury (A) crash: the
# MassDOT 2025 adaptation lists $655,000; replace with an Illinois value if available.
COST_K, COST_A = 15_988_000, 655_000
DISCOUNT_RATE, HORIZON_YEARS = 0.03, 5
TARGET_FACTOR, SLA_FACTOR = 0.68, 0.85      # SII target = 68% of baseline; SLA alert = 85%

RANDOM_SEED = 2026
