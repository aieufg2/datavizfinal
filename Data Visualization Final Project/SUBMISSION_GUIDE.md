# Chicago Vision Zero: Final Project Submission Guide

How this folder meets each deliverable in the professor's brief (*Final Project: The Executive Briefing & Interactive Decisioning*), and how to run and rehearse everything.

## 1. Deliverables checklist

| Brief requirement | File(s) | Status |
|---|---|---|
| Executive deck (.pptx) | `Chicago_VisionZero_Final_Executive_Deck_v5.pptx`: 12 content slides + a closing team slide. Every figure comes from the 2018–2025 Gold build; all charts are native PowerPoint charts | ✅ |
| Speaker script | `Final Scripts v3.docx`: matches v5 and includes live-demo cues (about 9.7 min narration + 3 min demo) | ✅ |
| Pipelines / EDA scripts (Python): ingestion, cleaning, transformation, feature engineering | `run_pipeline.py` + `pipeline/` | ✅ |
| Final cleaned, structured data asset for Tableau | `chicago_visionzero_final/data/` (2018–2025 live pull) | ✅ |
| **System A**: Tableau Enterprise Macro Monitor | `tableau/Chicago_VisionZero_System_A.twbx` (packaged) + `.twb` | ⚠️ generated starter; **open in Tableau, verify and re-save** (`tableau/TABLEAU_BUILD_GUIDE.md`) |
| **System B**: Streamlit app for interactivity, dynamic inputs and ML inference | `app/streamlit_app.py` + `chicago_visionzero_final/data/gold_model_lgbm.txt` | ✅ |
| Figure audit | `deck_tools/FACT_CHECK.md`: every deck figure with its source file, year and measure | ✅ |

## 2. Key numbers (2018–2025 Gold; deck, script and app agree)

| Measure | Value |
|---|---|
| Crashes / vehicle units / people | 877,922 / 1.79M / 1.93M |
| KSI crashes / KSI people | 16,023 / 18,862 |
| 2025 KSI crashes (vs 2018) | 1,573 (−30.2% from 2,255) |
| Held-out ROC-AUC, crashes-only → three tables | 0.663 → 0.826 (+16.3 pts) |
| 12 priority streets' share of KSI crashes | 21.5% (18.8% of all crashes), measured on entire street names |
| Capital plan (app defaults) | 12 corridors · $34.7M · ~128 severe crashes avoided per year (planning estimate) · 5-yr PV $923M · 26.6× BCR (13.3× at half effectiveness) |

**Capital and ROI assumptions**, the same in the app (Capital & ROI defaults), on slides 10–11 and in the script:
- Each severe crash is valued at **$1.57M**: a 6% fatal share × the FHWA $15.99M fatal-crash cost, plus 94% × the $655K serious-injury cost (2024$).
- Discount rate 3%; horizon 5 years.
- Planning crash-reduction factors of 26–36% (`pipeline/config.py`) are applied to each street's 2018–2025 average severe crashes per year.

**Caveats** (stated on the slides):
- Corridor figures cover **entire street names**, not only the named segments.
- All projected benefits are **planning estimates**.

## 3. System B and the brief

| Brief wording | Where in the app |
|---|---|
| Granular interactivity | Sidebar year and corridor filters; map toggles for severe-only and pedestrian/cyclist-only; hover detail |
| Dynamic user inputs | **Capital & ROI**: budget, horizon, effectiveness multiplier, crash costs. Corridors are funded in benefit-cost order and the waterfall redraws |
| ML model inference | **Risk model**: LightGBM scores any crash scenario live |
| Bullet graphs, waterfall, normalized dual-axis views | Corridor bullet graphs (68% target, 85% SLA); severe-crash waterfall; crashes vs KSI indexed to 2018; 24-hour exposure vs lethality |

**Live demo (about 3 minutes, after slide 9; cues are in the script):**
1. **Hotspots**: turn on *Pedestrian / cyclist crashes only*, then point to the corridors above their SLA.
2. **Risk model**: set 35 mph, dark, pedestrian involved, and read the probability. Then switch darkness off and watch it fall.
3. **Capital & ROI**: drag the budget from $34.7M to $15M. The app keeps the 4 best-value corridors: ~62 severe crashes avoided per year at a 33.1× BCR.

## 4. How to run (and how to test on another computer)

```bash
pip install -r requirements.txt          # macOS: brew install libomp  (needed by LightGBM)
streamlit run app/streamlit_app.py       # System B, using the shipped Gold files
# Tableau: open tableau/Chicago_VisionZero_System_A.twbx (see tableau/TABLEAU_BUILD_GUIDE.md)

# Optional, to rebuild everything from the Chicago Data Portal:
python run_pipeline.py                   # API pull 2018–2025 (~5M rows; set SOCRATA_APP_TOKEN; resume with --resume-ingest)
pip install -r deck_tools/requirements-deck.txt
python deck_tools/deck_facts.py          # refresh every deck/script figure
python deck_tools/build_deck.py          # rebuild deck v5 (template_deck_v4.pptx + facts)
python deck_tools/build_script.py        # rebuild the script
python tableau/build_tableau_workbook.py # rebuild the Tableau starter workbook
```

The submission zip ships the crash-level Gold file gzipped (`gold_chicago_crashes_clean.csv.gz`). The app reads it as is. Tableau uses the small `gold_hotspot_grid.csv` instead.

**Test on a second computer:**
1. Unzip the submission.
2. Install the requirements.
3. Start Streamlit. The Capital & ROI tab should show **$923M** and **26.6×** with default settings.
4. Open the `.twbx`. The KSI Trend should read **2,255 → 1,573**.
5. Check both against slides 2, 10 and 11.

## 5. Still to do before uploading

1. **Tableau**: open the generated `.twbx` in Tableau Desktop, fix anything that doesn't load (rebuild steps in the guide), add the bullet-graph reference lines and filters, then save as a packaged workbook.
2. **Rehearse** the 3 demo moves above; the full run is ~13 minutes, inside the 15-minute slot.
3. **Check the professor's upload limits.** The submission zip is about 105 MB; the raw Vehicles export and `pipeline_work/` are excluded. If the limit is lower, drop `gold_chicago_crashes_clean.csv.gz`; the app then needs `python run_pipeline.py` to recreate it.
4. **Synthetic files:**
   - `data_standin/` holds synthetic test data and is left out of the submission.
   - The team's early notebooks (`Data Visu Final Code*.html`) and `charts/` matplotlib images use hand-entered data. They are no longer used and are also left out.
