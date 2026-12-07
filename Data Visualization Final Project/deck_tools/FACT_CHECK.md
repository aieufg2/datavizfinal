# Deck fact check

Every figure in the v5 deck and script, generated from `chicago_visionzero_final/data/` (live pull 2026-12-06). Re-run `python deck_tools/deck_facts.py` after any pipeline run.

| Figure | Value | Year | Measure | Source file |
|---|---|---|---|---|
| `crashes` | 877,922 | 2018–2025 | crash records in window | pipeline_summary.json |
| `vehicles` | 1.79M | 2018–2025 | vehicle-unit records | pipeline_summary.json |
| `people` | 1.93M | 2018–2025 | person records | pipeline_summary.json |
| `ksi_crashes` | 16,023 | 2018–2025 | KSI crashes (≥1 fatal or incapacitating) | pipeline_summary.json |
| `ksi_people` | 18,862 | 2018–2025 | KSI people | pipeline_summary.json |
| `fatal_crashes` | 984 | 2018–2025 | fatal crashes | pipeline_summary.json |
| `total_2025` | 109,120 | 2025 | Total_Crashes | gold_annual_citywide_trends.csv |
| `total_2018` | 118,952 | 2018 | Total_Crashes | gold_annual_citywide_trends.csv |
| `ksi_cr_2025` | 1,573 | 2025 | Severe_Injury_Crashes | gold_annual_citywide_trends.csv |
| `ksi_cr_2018` | 2,255 | 2018 | Severe_Injury_Crashes | gold_annual_citywide_trends.csv |
| `ksi_pp_2025` | 1,803 | 2025 | KSI_Persons | gold_annual_citywide_trends.csv |
| `ksi_pp_2018` | 2,630 | 2018 | KSI_Persons | gold_annual_citywide_trends.csv |
| `fatalities_2025` | 93 | 2025 | Fatal_Injuries_CPD | gold_annual_citywide_trends.csv |
| `fatalities_2018` | 127 | 2018 | Fatal_Injuries_CPD | gold_annual_citywide_trends.csv |
| `total_change` | -8.3% | 2018→2025 | % change in Total_Crashes | gold_annual_citywide_trends.csv |
| `ksi_cr_change` | -30.2% | 2018→2025 | % change in Severe_Injury_Crashes | gold_annual_citywide_trends.csv |
| `ksi_pp_change` | -31.4% | 2018→2025 | % change in KSI_Persons | gold_annual_citywide_trends.csv |
| `ksi_drivers_2025` | 848 | 2025 | KSI drivers | gold_annual_citywide_trends.csv |
| `ksi_passengers_2025` | 357 | 2025 | KSI passengers | gold_annual_citywide_trends.csv |
| `ksi_pedestrians_2025` | 404 | 2025 | KSI pedestrians | gold_annual_citywide_trends.csv |
| `ksi_cyclists_2025` | 182 | 2025 | KSI cyclists | gold_annual_citywide_trends.csv |
| `occ_ksi_y1` | 1,205 | 2025 | KSI drivers + passengers | gold_annual_citywide_trends.csv |
| `vru_ksi_y1` | 586 | 2025 | KSI pedestrians + cyclists | gold_annual_citywide_trends.csv |
| `occ_share_y1` | 66.8% | 2025 | occupant share of KSI people | gold_annual_citywide_trends.csv |
| `vru_share_y1` | 32.5% | 2025 | pedestrian + cyclist share of KSI people | gold_annual_citywide_trends.csv |
| `dark_fatal_y1` | 67% | 2025 | share of fatal crashes in darkness / dusk / dawn | gold_annual_citywide_trends.csv |
| `rate_driver` | 0.6% | 2018–2025 | KSI rate per driver involved | gold_road_user_ksi.csv |
| `rate_passenger` | 1.0% | 2018–2025 | KSI rate per passenger involved | gold_road_user_ksi.csv |
| `rate_pedestrian` | 17.1% | 2018–2025 | KSI rate per pedestrian involved | gold_road_user_ksi.csv |
| `rate_cyclist` | 9.0% | 2018–2025 | KSI rate per cyclist involved | gold_road_user_ksi.csv |
| `occ_rate` | 0.70% | 2018–2025 | KSI rate per occupant involved | gold_road_user_ksi.csv |
| `vru_rate` | 13.9% | 2018–2025 | KSI rate per pedestrian/cyclist involved | gold_road_user_ksi.csv |
| `vru_multiplier` | 20× | 2018–2025 | pedestrian/cyclist vs occupant KSI rate per person | gold_road_user_ksi.csv |
| `rr_ksi_dark` | 1.7× | 2018–2025 | KSI-crash rate ratio, IS_DARK=1 vs 0 | gold_chicago_crashes_clean.csv |
| `rr_fatal_dark` | 3.8× | 2018–2025 | fatal-crash rate ratio, IS_DARK=1 vs 0 | gold_chicago_crashes_clean.csv |
| `rr_ksi_speed35` | 1.6× | 2018–2025 | KSI-crash rate ratio, SPEED_GE_35=1 vs 0 | gold_chicago_crashes_clean.csv |
| `rr_fatal_speed35` | 1.8× | 2018–2025 | fatal-crash rate ratio, SPEED_GE_35=1 vs 0 | gold_chicago_crashes_clean.csv |
| `rr_ksi_vru` | 11.2× | 2018–2025 | KSI-crash rate ratio, VRU_INVOLVED=1 vs 0 | gold_chicago_crashes_clean.csv |
| `rr_fatal_vru` | 11.4× | 2018–2025 | fatal-crash rate ratio, VRU_INVOLVED=1 vs 0 | gold_chicago_crashes_clean.csv |
| `rr_ksi_left` | 1.8× | 2018–2025 | KSI-crash rate ratio, ANY_LEFT_TURN=1 vs 0 | gold_chicago_crashes_clean.csv |
| `rr_fatal_left` | 0.8× | 2018–2025 | fatal-crash rate ratio, ANY_LEFT_TURN=1 vs 0 | gold_chicago_crashes_clean.csv |
| `rr_ksi_heavy` | 0.7× | 2018–2025 | KSI-crash rate ratio, ANY_HEAVY_VEHICLE=1 vs 0 | gold_chicago_crashes_clean.csv |
| `rr_fatal_heavy` | 0.8× | 2018–2025 | fatal-crash rate ratio, ANY_HEAVY_VEHICLE=1 vs 0 | gold_chicago_crashes_clean.csv |
| `rr_ksi_unres` | 2.2× | 2018–2025 | KSI-crash rate ratio, ANY_UNRESTRAINED=1 vs 0 | gold_chicago_crashes_clean.csv |
| `rr_fatal_unres` | 3.5× | 2018–2025 | fatal-crash rate ratio, ANY_UNRESTRAINED=1 vs 0 | gold_chicago_crashes_clean.csv |
| `veh_Motorcycle / moped` | 167.1 | 2018–2025 | units in KSI crashes per 1,000 Motorcycle / moped units | gold_vehicle_type_severity.csv |
| `veh_Passenger car` | 17.2 | 2018–2025 | units in KSI crashes per 1,000 Passenger car units | gold_vehicle_type_severity.csv |
| `veh_Pickup truck` | 15.9 | 2018–2025 | units in KSI crashes per 1,000 Pickup truck units | gold_vehicle_type_severity.csv |
| `veh_Van / minivan` | 15.8 | 2018–2025 | units in KSI crashes per 1,000 Van / minivan units | gold_vehicle_type_severity.csv |
| `veh_SUV` | 14.9 | 2018–2025 | units in KSI crashes per 1,000 SUV units | gold_vehicle_type_severity.csv |
| `veh_Other / unknown` | 11.8 | 2018–2025 | units in KSI crashes per 1,000 Other / unknown units | gold_vehicle_type_severity.csv |
| `veh_Bus` | 11.3 | 2018–2025 | units in KSI crashes per 1,000 Bus units | gold_vehicle_type_severity.csv |
| `veh_Commercial truck` | 10.6 | 2018–2025 | units in KSI crashes per 1,000 Commercial truck units | gold_vehicle_type_severity.csv |
| `moto_vs_car` | 9.7× | 2018–2025 | motorcycle vs passenger-car KSI per 1,000 units | gold_vehicle_type_severity.csv |
| `car_fatal_share` | 69% | 2018–2025 | share of fatal motor-vehicle crashes involving a passenger car | gold_vehicle_type_severity.csv |
| `left_share` | 19% | 2018–2025 | multi-vehicle KSI crashes with ≥1 left-turning unit | gold_maneuver_ksi.csv |
| `straight_share` | 88% | 2018–2025 | multi-vehicle KSI crashes with ≥1 straight-ahead unit | gold_maneuver_ksi.csv |
| `belted_rate` | 0.31% | 2018–2025 | KSI rate, belted occupants (no airbag deployment) | gold_occupant_protection_ksi.csv |
| `unres_rate` | 2.25% | 2018–2025 | KSI rate, unrestrained occupants | gold_occupant_protection_ksi.csv |
| `unres_mult` | 7.3× | 2018–2025 | unrestrained vs belted KSI rate | gold_occupant_protection_ksi.csv |
| `restraint_unknown` | 51% | 2018–2025 | occupants with unknown restraint | gold_occupant_protection_ksi.csv |
| `eve_share` | 34.5% | 2018–2025 | KSI crashes 15:00–20:59 | gold_chicago_crashes_clean.csv |
| `night_share` | 22.6% | 2018–2025 | KSI crashes 21:00–02:59 | gold_chicago_crashes_clean.csv |
| `eve_y1` | 542 | 2025 | KSI crashes 15:00–20:59 | gold_chicago_crashes_clean.csv |
| `night_y1` | 362 | 2025 | KSI crashes 21:00–02:59 | gold_chicago_crashes_clean.csv |
| `fatal_peak_hour` | 3:00 | 2018–2025 | hour with highest fatal-crash rate | gold_hourly_vru_lighting_profile.csv |
| `fatal_peak_idx` | 4.3× | 2018–2025 | fatal-crash rate at peak hour vs all-hour average | gold_hourly_vru_lighting_profile.csv |
| `corr_ksi_share` | 21.5% | 2018–2025 | share of KSI crashes on the 12 priority streets (whole street names) | gold_chicago_crashes_clean.csv |
| `corr_crash_share` | 18.8% | 2018–2025 | share of all crashes on the 12 priority streets | gold_chicago_crashes_clean.csv |
| `corr_ksi_count` | 3,446 | 2018–2025 | KSI crashes on the 12 priority streets | gold_chicago_crashes_clean.csv |
| `top8_share` | 17.2% | 2018–2025 | share of KSI crashes on the top-8 priority streets | gold_chicago_crashes_clean.csv |
| `milwaukee_cyc` | 27% | 2018–2025 | cyclist share of KSI people, Milwaukee Ave | gold_corridor_road_user_ksi.csv |
| `big4_occ_min` | 67% | 2018–2025 | lowest occupant share of KSI, Western/Ashland/Cicero/Pulaski | gold_corridor_road_user_ksi.csv |
| `big4_occ_max` | 79% | 2018–2025 | highest occupant share of KSI, Western/Ashland/Cicero/Pulaski | gold_corridor_road_user_ksi.csv |
| `auc_base` | 0.663 | 2018–2025 | held-out ROC-AUC, Crashes-only features | gold_model_metrics.json |
| `auc_tri` | 0.826 | 2018–2025 | held-out ROC-AUC, all three tables | gold_model_metrics.json |
| `auc_gain` | +16.3 pts | 2018–2025 | ROC-AUC gain | gold_model_metrics.json |
| `n_test` | 219,481 | 2018–2025 | held-out test crashes | gold_model_metrics.json |
| `driver_1` | Motor vehicle units | 2018–2025 | #1 feature by mean |SHAP| (Vehicles) | gold_model_drivers.csv |
| `driver_2` | Intersection-related | 2018–2025 | #2 feature by mean |SHAP| (Crashes) | gold_model_drivers.csv |
| `driver_3` | Hit-and-run | 2018–2025 | #3 feature by mean |SHAP| (Crashes) | gold_model_drivers.csv |
| `driver_4` | Posted speed limit (mph) | 2018–2025 | #4 feature by mean |SHAP| (Crashes) | gold_model_drivers.csv |
| `driver_5` | Darkness / dusk / dawn | 2018–2025 | #5 feature by mean |SHAP| (Crashes) | gold_model_drivers.csv |
| `cap_corridors` | 12 | plan | corridors funded (app default budget) | gold_corridor_capital_allocation.csv |
| `cap_capex` | $34.7M | plan | total CapEx, 12 corridor packages | gold_corridor_capital_allocation.csv |
| `cap_base` | 431 | 2018–2025 | severe crashes / yr on the 12 streets (2018–25 average) | gold_corridor_capital_allocation.csv |
| `cap_saved_yr` | 128 | plan | severe crashes avoided / yr (planning estimate) | gold_corridor_capital_allocation.csv |
| `cap_saved_5yr` | 640 | plan | severe crashes avoided over 5 yrs | gold_corridor_capital_allocation.csv |
| `cap_pct` | 29.7% | plan | reduction on funded corridors | gold_corridor_capital_allocation.csv |
| `cap_pct_city` | 6.4% | plan | reduction vs citywide average KSI crashes / yr | pipeline_summary.json |
| `cap_pv` | $923M | plan | 5-yr present value of avoided crash costs | app Capital & ROI defaults |
| `cap_bcr` | 26.6× | plan | portfolio benefit-cost ratio | app Capital & ROI defaults |
| `cap_val` | $1.57M | 2024$ | value per severe crash (6% fatal share × FHWA K + 94% × A) | pipeline/config.py |
| `cap_bcr_half` | 13.3× | plan | BCR if interventions work half as well | app Capital & ROI defaults |
| `cap15_n` | 4 | plan | corridors funded with a $15M budget | app Capital & ROI |
| `cap15_saved` | 62 | plan | severe crashes avoided / yr with $15M | app Capital & ROI |
| `cap15_bcr` | 33.1× | plan | BCR with $15M | app Capital & ROI |
| `dq_gps` | 99.2% | 2018–2025 | valid GPS | gold_data_quality_audit.csv |
| `dq_cause` | 55.1% | 2018–2025 | informative primary cause | gold_data_quality_audit.csv |
