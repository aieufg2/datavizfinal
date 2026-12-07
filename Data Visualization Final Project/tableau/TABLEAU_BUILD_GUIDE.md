# System A: Tableau Macro Monitor

`build_tableau_workbook.py` writes a starter workbook connected to the Gold CSVs:

| File | Use |
|---|---|
| `Chicago_VisionZero_System_A.twbx` | Packaged: workbook + the 5 Gold CSVs it needs (about 0.3 MB zipped). Submit this one. |
| `Chicago_VisionZero_System_A.twb` | Unpackaged: reads `../chicago_visionzero_final/data/` directly, for refreshing after a pipeline run |

> **Status:** these files were generated without Tableau available. Open the `.twbx` in Tableau Desktop (2023.1 or later), check each sheet against the table below, then use **File → Save As → Tableau Packaged Workbook** to let Tableau write the final `.twbx`. If anything fails to open, build it by hand with §2. It takes about 20 minutes.

## 1. Open, refresh, re-package

1. Open `tableau/Chicago_VisionZero_System_A.twbx`.
2. **Data → Refresh All Extracts / Refresh** (or press F5 on each data source).
3. If Tableau asks for a file location, point it to `chicago_visionzero_final/data/`.
4. Check the five sheets and the dashboard, then **File → Save As → Packaged Workbook (.twbx)** to overwrite.

## 2. Sheets (build or verify)

| Sheet | Data source (CSV) | Columns | Rows | Marks |
|---|---|---|---|---|
| KSI Trend | gold_annual_citywide_trends | Year (discrete) | SUM(Severe_Injury_Crashes) | Line; add SUM(Total_Crashes) on a dual axis if you want the volume contrast |
| Road User Risk | gold_road_user_ksi | SUM(KSI_Rate_Pct) | Road_User | Bar; colour = Road_User |
| Corridor Severity (bullet graph) | gold_corridor_capital_allocation | SUM(Severe_Injury_Crashes) | Corridor_Name (sort descending) | Bar; **Analytics → Reference Line**, per cell: SII_Target_Benchmark (target, 68%) and SLA_Critical_Threshold (alert, 85%); colour = Darkness_Severe_Pct |
| Hourly KSI | gold_hourly_vru_lighting_profile | Hour (discrete) | SUM(KSI_Crashes_Per_Year) | Bar; colour = SUM(Dark_Share_Pct) |
| Hotspot Map | gold_hotspot_grid | Longitude (generated or AVG) | Latitude | Circle; Detail = Cell_ID; Size and Colour = SUM(KSI_Crashes). **Filters: Year, Road_User_Class, Corridor_Name** (show as dropdowns) |

**Dashboard "System A · Macro Monitor"** (1440 × 900):
- **Top row:** KSI Trend | Road User Risk | Hourly KSI
- **Bottom row:** Corridor Severity | Hotspot Map
- **Filters:** apply the Year and Road_User_Class filters to all worksheets that use the related data source

## 3. Numbers to check against the deck (2018–2025 Gold)

| Check | Expected |
|---|---|
| KSI Trend, 2018 → 2025 | 2,255 → 1,573 KSI crashes |
| Road User Risk | Pedestrian 17.1%, Cyclist 9.0% (8.95 in the CSV), Passenger 1.0%, Driver 0.6% |
| Corridor Severity, top 3 | Pulaski 60, Western 55, Cicero 51 severe crashes per year |
| Hotspot Map | SUM(KSI_Crashes) with all filters cleared = 15,917 (geocoded KSI crashes; 16,023 in total) |

Corridor figures cover entire street names, not only the named segments.
