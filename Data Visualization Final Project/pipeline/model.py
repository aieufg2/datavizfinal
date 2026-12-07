"""
Predictive risk model (slide 8): LightGBM, crashes-only baseline vs tri-dataset.

Outputs
  gold_model_metrics.json   ROC-AUC for both feature sets on a held-out 25% test set
  gold_model_drivers.csv    mean |SHAP| per feature (LightGBM's built-in TreeSHAP,
                            pred_contrib=True) and the unadjusted relative risk
  gold_model_roc.csv        ROC curve points for the tri-dataset model
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import config as C

CRASH_FEATURES = {  # feature: (label, source table)
    "SPEED_GE_35": ("Posted speed ≥ 35 mph", "Crashes"),
    "POSTED_SPEED_LIMIT": ("Posted speed limit (mph)", "Crashes"),
    "IS_DARK": ("Darkness / dusk / dawn", "Crashes"),
    "HOUR": ("Hour of day", "Crashes"),
    "INTERSECTION": ("Intersection-related", "Crashes"),
    "HIT_AND_RUN": ("Hit-and-run", "Crashes"),
    "WET_SURFACE": ("Wet / snow / ice surface", "Crashes"),
    "NO_CONTROL": ("No traffic control", "Crashes"),
    "SIGNALIZED": ("Signalized location", "Crashes"),
}
TRI_FEATURES = {
    "PED_INVOLVED": ("Pedestrian involved", "People"),
    "CYC_INVOLVED": ("Cyclist involved", "People"),
    "ANY_UNRESTRAINED": ("Unrestrained occupant", "People"),
    "ANY_IMPAIRED": ("Impaired driver / person", "People"),
    "ANY_HEAVY_VEHICLE": ("Heavy vehicle (SUV, pickup, truck, bus)", "Vehicles"),
    "ANY_LEFT_TURN": ("Left-turn maneuver", "Vehicles"),
    "MOTOR_UNITS": ("Motor vehicle units", "Vehicles"),
}


def run(df: pd.DataFrame, out_dir) -> dict:
    try:
        import lightgbm as lgb
        from sklearn.metrics import roc_auc_score, roc_curve
        from sklearn.model_selection import train_test_split
    except ImportError:
        print("  ! lightgbm / scikit-learn not installed: skipping the model step (pip install -r requirements.txt)")
        return {}
    y = df["IS_KSI"].astype(int).to_numpy()
    if y.sum() < 50:
        print("  ! too few KSI crashes to train a model")
        return {}
    feats_tri = list(CRASH_FEATURES) + list(TRI_FEATURES)
    X = df[feats_tri].astype(float)
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25, random_state=C.RANDOM_SEED, stratify=y)
    params = dict(n_estimators=400, learning_rate=0.05, num_leaves=31, min_child_samples=50, subsample=0.8,
                  subsample_freq=1, colsample_bytree=0.9, random_state=C.RANDOM_SEED, verbose=-1)
    base = lgb.LGBMClassifier(**params).fit(Xtr[list(CRASH_FEATURES)], ytr)
    tri = lgb.LGBMClassifier(**params).fit(Xtr, ytr)
    p_base = base.predict_proba(Xte[list(CRASH_FEATURES)])[:, 1]
    p_tri = tri.predict_proba(Xte)[:, 1]
    auc_base, auc_tri = roc_auc_score(yte, p_base), roc_auc_score(yte, p_tri)

    sample = Xte.sample(min(len(Xte), 50_000), random_state=C.RANDOM_SEED)
    shap = tri.predict(sample, pred_contrib=True)[:, :-1]          # last column = expected value
    labels = {**CRASH_FEATURES, **TRI_FEATURES}
    rows = []
    for j, f in enumerate(feats_tri):
        x = df[f].astype(float)
        binary = set(np.unique(x.dropna())) <= {0.0, 1.0}
        rr = (df.loc[x == 1, "IS_KSI"].mean() / df.loc[x == 0, "IS_KSI"].mean()) if binary and (x == 1).any() else np.nan
        rows.append({"Feature": labels[f][0], "Dataset": labels[f][1], "Mean_Abs_SHAP": float(np.abs(shap[:, j]).mean()),
                     "Relative_Risk": round(float(rr), 2) if pd.notna(rr) else np.nan})
    drivers = pd.DataFrame(rows).sort_values("Mean_Abs_SHAP", ascending=False)
    drivers.to_csv(out_dir / "gold_model_drivers.csv", index=False)
    fpr, tpr, _ = roc_curve(yte, p_tri)
    idx = np.unique(np.linspace(0, len(fpr) - 1, 60).astype(int))
    pd.DataFrame({"FPR": fpr[idx], "TPR": tpr[idx]}).to_csv(out_dir / "gold_model_roc.csv", index=False)
    metrics = {"model": "LightGBM (gradient-boosted trees)", "target": "KSI crash (fatal or incapacitating)",
               "auc_crashes_only": round(float(auc_base), 3), "auc_tri_dataset": round(float(auc_tri), 3),
               "auc_gain_pts": round(100 * float(auc_tri - auc_base), 1),
               "n_train": int(len(Xtr)), "n_test": int(len(Xte)), "ksi_rate_pct": round(100 * float(y.mean()), 2)}
    metrics["features"] = feats_tri
    metrics["feature_labels"] = {f: labels[f][0] for f in feats_tri}
    tri.booster_.save_model(str(out_dir / "gold_model_lgbm.txt"))   # loaded by Streamlit for live scoring
    (out_dir / "gold_model_metrics.json").write_text(json.dumps(metrics, indent=2))
    return metrics
