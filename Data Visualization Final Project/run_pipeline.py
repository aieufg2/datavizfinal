"""
Chicago Vision Zero: Tri-Dataset pipeline runner (Bronze → Silver → Gold → model)

    python run_pipeline.py                  # auto: local CSV exports if present, else Socrata API
    python run_pipeline.py --source api     # always pull from the API (2018-2025, slow; set SOCRATA_APP_TOKEN)
    python run_pipeline.py --source local   # only use CSV exports in data_raw/
    python run_pipeline.py --standin        # offline synthetic stand-in → chicago_visionzero_final/data_standin/

Gold files land in chicago_visionzero_final/data/ (Tableau + Streamlit read them).
The previous Gold files are backed up automatically before being replaced.
"""
import argparse
import json
import time

from pipeline import clean, gold, ingest, model, standin
from pipeline import config as C


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["auto", "api", "local"], default="auto")
    ap.add_argument("--standin", action="store_true")
    ap.add_argument("--standin-crashes", type=int, default=120_000)
    ap.add_argument("--limit", type=int, default=None, help="API smoke test: max rows per table")
    ap.add_argument("--skip-ingest", action="store_true", help="reuse existing Bronze files")
    ap.add_argument("--resume-ingest", action="store_true", help="resume an interrupted ingestion")
    ap.add_argument("--no-model", action="store_true")
    a = ap.parse_args()
    t = time.time()

    print("== BRONZE ==")
    if a.skip_ingest:
        manifest = json.loads((C.BRONZE / "manifest.json").read_text())
    elif a.standin:
        manifest = standin.run(a.standin_crashes)
    else:
        manifest = ingest.run(a.source, a.limit, a.resume_ingest)
    out = C.GOLD_STANDIN if manifest.get("mode") == "standin" else C.GOLD

    print("== SILVER ==")
    raw, df, pe, ve = clean.run()
    for s in clean.LOG:
        print(f"  [{s['table']:>8}] {s['step']:<22} {s['rows_affected']:>9,}  {s['rule']}")

    print("== GOLD ==")
    summary = gold.run(raw, df, pe, ve, manifest, out)
    print(f"  {summary['crashes_in_window']:,} crashes · {summary['ksi_crashes']:,} KSI crashes · "
          f"{summary['ksi_persons']:,} KSI people")
    if not a.no_model:
        print("== MODEL ==")
        m = model.run(df, out)
        if m:
            print(f"  ROC-AUC crashes-only {m['auc_crashes_only']} → tri-dataset {m['auc_tri_dataset']}")
    print(f"Done in {time.time() - t:.0f}s → {out}")
    if manifest.get("mode") == "standin":
        print("  !! STAND-IN data: for testing only. Run without --standin for real numbers.")


if __name__ == "__main__":
    main()
