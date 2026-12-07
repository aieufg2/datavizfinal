"""
BRONZE: ingest the three Socrata tables exactly as received (strings).

Sources, in order of preference (`--source auto`):
  1. local CSV exports in data_raw/ or "Tableau Data Engineering Code/"
     (Data Portal → Export → CSV), matched by the file_glob in config.py
  2. the Socrata SODA API for any table not found locally
"""
from __future__ import annotations

import json
import os
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from . import config as C
from .clean import parse_dates

COLS = {"crashes": C.CRASH_COLS, "vehicles": C.VEHICLE_COLS, "people": C.PEOPLE_COLS}


def find_local(name: str) -> Path | None:
    hits = []
    for d in C.RAW_DIRS:
        if d.exists():
            hits += sorted(d.glob(C.DATASETS[name]["file_glob"]))
    return hits[-1] if hits else None


def read_local(path: Path, cols: list[str]) -> pd.DataFrame:
    header = pd.read_csv(path, nrows=0).columns
    use = [c for c in cols if c in header]
    try:
        df = pd.read_csv(path, usecols=use, dtype="string", low_memory=False)
    except pd.errors.ParserError:
        # a truncated download ends mid-row: keep every complete row
        print(f"  ! {path.name} is truncated; reading complete rows only")
        df = pd.read_csv(path, usecols=use, dtype="string", engine="python", on_bad_lines="skip")
    for c in cols:
        if c not in df.columns:
            df[c] = pd.NA
    return df[cols]


def pull_api(name: str, cols: list[str], limit: int | None = None, resume: bool = False) -> int:
    url = f"{C.SOCRATA}/resource/{C.DATASETS[name]['id']}.json"
    where = f"crash_date between '{C.START_DATE}T00:00:00' and '{C.END_DATE}T23:59:59'"
    headers = {"X-App-Token": os.environ[C.APP_TOKEN_ENV]} if os.environ.get(C.APP_TOKEN_ENV) else {}
    select = ",".join(c.lower() for c in cols)
    pages = C.BRONZE / f".{name}_pages"
    pages.mkdir(exist_ok=True)
    signature = {"dataset": C.DATASETS[name]["id"], "columns": cols, "where": where,
                 "page_size": C.PAGE_SIZE, "limit": limit}
    meta = pages / "request.json"
    if meta.exists():
        if not resume:
            raise RuntimeError(f"Unfinished download in {pages}; use --resume-ingest or remove that folder.")
        if json.loads(meta.read_text()) != signature:
            raise RuntimeError(f"Download settings changed; remove {pages} before starting a new download.")
    else:
        meta.write_text(json.dumps(signature))
    off = 0
    with requests.Session() as s:
        while True:
            n = C.PAGE_SIZE if limit is None else min(C.PAGE_SIZE, limit - off)
            if n <= 0:
                break
            params = {"$where": where, "$order": ":id", "$limit": n, "$offset": off, "$select": select}
            page_path = pages / f"{off:012d}.json"
            if resume and page_path.exists():
                page = json.loads(page_path.read_text())
            else:
                for attempt in range(5):
                    try:
                        r = s.get(url, params=params, headers=headers, timeout=180)
                        if r.status_code == 400 and "$select" in params:
                            params.pop("$select")
                            continue
                        r.raise_for_status()
                        break
                    except (requests.ConnectionError, requests.Timeout, requests.HTTPError):
                        if attempt == 4:
                            raise
                        print(f"  {name}: request failed, retrying page at {off:,}")
                        time.sleep(2 ** attempt)
                page = r.json()
                tmp = page_path.with_suffix(".tmp")
                tmp.write_text(json.dumps(page))
                tmp.replace(page_path)
            off += len(page)
            print(f"  {name}: {off:,} rows")
            if len(page) < n:
                break
    target = C.BRONZE / f"{name}.csv"
    tmp = target.with_suffix(".csv.tmp")
    first = True
    for path in sorted(pages.glob("[0-9]*.json")):
        df = pd.DataFrame(json.loads(path.read_text())).astype("string")
        df.columns = [c.upper() for c in df.columns]
        for c in cols:
            if c not in df.columns:
                df[c] = pd.NA
        df[cols].to_csv(tmp, index=False, mode="w" if first else "a", header=first)
        first = False
    if first:
        pd.DataFrame(columns=cols).to_csv(tmp, index=False)
    tmp.replace(target)
    return off


def run(source: str = "auto", limit: int | None = None, resume: bool = False) -> dict:
    C.BRONZE.mkdir(parents=True, exist_ok=True)
    manifest_path = C.BRONZE / "manifest.partial.json"
    if resume and manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        if manifest["window"] != [C.START_DATE, C.END_DATE] or manifest.get("limit") != limit or manifest.get("source") != source:
            raise RuntimeError("The partial manifest uses different ingestion settings.")
    else:
        manifest = {"mode": "live", "pulled_utc": datetime.now(timezone.utc).isoformat(),
                    "window": [C.START_DATE, C.END_DATE], "tables": {}, "limit": limit, "source": source}
    for name, cols in COLS.items():
        if resume and name in manifest["tables"] and (C.BRONZE / f"{name}.csv").exists():
            print(f"Reusing completed Bronze table: {name}")
            continue
        local = find_local(name) if source in ("auto", "local") else None
        df = None
        if local is not None:
            print(f"Reading {name} from {local.name}")
            df, origin = read_local(local, cols), f"local:{local.name}"
            d = parse_dates(df["CRASH_DATE"])
            lo, hi = d.min(), d.max()
            short = lo > pd.Timestamp(C.START_DATE) + pd.Timedelta(days=31) or hi < pd.Timestamp(C.END_DATE) - pd.Timedelta(days=31)
            if short:
                msg = (f"  ! {local.name} covers {lo:%Y-%m-%d}..{hi:%Y-%m-%d}, not the full window "
                       f"{C.START_DATE}..{C.END_DATE}")
                if source == "auto":
                    print(msg + " → pulling this table from the API instead")
                    df = None
                else:
                    print(msg + " → using it anyway (--source local)")
        if df is not None:
            pass
        elif source == "local" and local is None:
            raise FileNotFoundError(
                f"No local CSV for {name}. Download it from {C.SOCRATA}/d/{C.DATASETS[name]['id']} "
                f"(Export → CSV) into data_raw/, or run with --source api.")
        else:
            print(f"Pulling {name} ({C.DATASETS[name]['id']}) from the Socrata API")
            rows, origin = pull_api(name, cols, limit, resume), "api"
        if df is not None:
            df.to_csv(C.BRONZE / f"{name}.csv", index=False)
            rows = len(df)
        manifest["tables"][name] = {"id": C.DATASETS[name]["id"], "rows": rows, "origin": origin}
        manifest_path.write_text(json.dumps(manifest, indent=2))
        pages = C.BRONZE / f".{name}_pages"
        if pages.exists() and origin == "api":
            shutil.rmtree(pages)
    (C.BRONZE / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest
