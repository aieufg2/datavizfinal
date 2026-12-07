# Chicago Vision Zero: Tri-Dataset Multi-Modal Crash Analytics

Crashes (85ca-t3if) + Vehicles (68nd-jvt3) + People (u6pd-qa9d), City of Chicago Data Portal, 2018–2025.
Team: Noah Fisher · Joe Hu.

```bash
pip install -r requirements.txt
streamlit run app/streamlit_app.py     # System B: decision engine (uses the shipped Gold files)
python run_pipeline.py                 # optional: rebuild Bronze → Silver → Gold → LightGBM from the API
```

On macOS, LightGBM also requires OpenMP (`brew install libomp`). After a pipeline rebuild, interact with or refresh the app to load the updated files. If an API download is interrupted, resume with the same options and `--resume-ingest`; completed tables and downloaded pages are reused. Start a fresh run rather than resuming if the source data has changed substantially.

For Streamlit Community Cloud, select this repository, the `main` branch, and
`main.py` as the entry point. The repository-root `requirements.txt` installs
the project dependencies. The crash-level Gold data is shipped compressed;
raw source downloads and pipeline scratch files are not included in Git.

| Folder / file | What it is |
|---|---|
| `Chicago_VisionZero_Final_Executive_Deck_v5.pptx` | Executive deck: 12 content slides + closing team slide, all figures from the 2018–2025 Gold build, native charts |
| `Final Scripts v3.docx` | Speaker script matching v5, with live-demo cues |
| `tableau/` | System A: `Chicago_VisionZero_System_A.twbx` (packaged), `.twb`, build guide and generator |
| `app/streamlit_app.py` | System B (Streamlit + Plotly + live LightGBM scoring) |
| `run_pipeline.py`, `pipeline/` | Ingestion (Socrata API or CSV exports) → cleaning → relational joins → feature store → Gold marts → model |
| `chicago_visionzero_final/data/` | Gold CSVs, model files (`gold_model_lgbm.txt`, `gold_model_metrics.json`) and `pipeline_summary.json` |
| `deck_tools/` | `deck_facts.py` (every deck figure from Gold), `FACT_CHECK.md`, deck and script builders |
| `SUBMISSION_GUIDE.md` | Deliverables vs the brief, key numbers, assumptions, demo path, test steps |

Pipeline modules: `config.py` (every assumption), `ingest.py` (Bronze), `clean.py` (Silver: hygiene, taxonomy, joins, feature store), `gold.py` (marts incl. Tableau hotspot grid), `model.py` (LightGBM + TreeSHAP), `standin.py` (offline synthetic test data → `data_standin/`, testing only).

Corridor figures cover entire street names, not only the named segments; projected capital benefits are planning estimates.
