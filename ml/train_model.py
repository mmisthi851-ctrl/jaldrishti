"""Train the JalDrishti water-safety classifier.

Input : data/water_quality_synthetic.csv  (synthetic, see ml/generate_data.py)
Output: models/water_model.joblib, models/metrics.json

The model is a soft-voting ensemble of a Random Forest and a Gradient Boosting
classifier. Both are tree ensembles, so the app can explain a prediction by
re-running it with one parameter at a time reset to a clean reference value
(ablation). Nothing here needs a GPU, a network call or an API key.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier, VotingClassifier
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

sys.path.insert(0, str(Path(__file__).resolve().parent))
from thresholds import PARAM_KEYS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "water_quality_synthetic.csv"
MODEL_DIR = ROOT / "models"


def build_model() -> VotingClassifier:
    rf = RandomForestClassifier(
        n_estimators=400,
        max_depth=14,
        min_samples_leaf=3,
        max_features="sqrt",
        class_weight="balanced",
        n_jobs=1,
        random_state=42,
    )
    gb = GradientBoostingClassifier(
        n_estimators=250,
        learning_rate=0.06,
        max_depth=3,
        subsample=0.9,
        random_state=42,
    )
    return VotingClassifier(estimators=[("rf", rf), ("gb", gb)], voting="soft")


def main() -> None:
    df = pd.read_csv(DATA)
    X = df[PARAM_KEYS].astype(float)
    y = df["unsafe"].astype(int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    model = build_model()
    model.fit(X_train, y_train)

    proba = model.predict_proba(X_test)[:, 1]
    pred = (proba >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_test, pred).ravel()

    fpr, tpr, _ = roc_curve(y_test, proba)
    # Down-sample the ROC curve for the app/dashboard chart.
    idx = np.linspace(0, len(fpr) - 1, 60).astype(int)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=7)
    cv_scores = cross_val_score(build_model(), X, y, cv=cv, scoring="roc_auc", n_jobs=-1)

    # Feature importance: average of the two estimators' impurity importance.
    rf_imp = model.named_estimators_["rf"].feature_importances_
    gb_imp = model.named_estimators_["gb"].feature_importances_
    importance = 0.5 * rf_imp + 0.5 * gb_imp
    imp = sorted(
        [{"key": k, "importance": float(v)} for k, v in zip(PARAM_KEYS, importance)],
        key=lambda r: r["importance"],
        reverse=True,
    )

    # Threshold sweep: show what happens to precision/recall as the cutoff moves.
    sweep = []
    for t in [0.3, 0.4, 0.5, 0.6, 0.7]:
        p = (proba >= t).astype(int)
        sweep.append(
            {
                "threshold": t,
                "precision": round(float(precision_score(y_test, p, zero_division=0)), 3),
                "recall": round(float(recall_score(y_test, p, zero_division=0)), 3),
                "accuracy": round(float(accuracy_score(y_test, p)), 3),
            }
        )

    metrics = {
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset_rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "unsafe_rate": round(float(y.mean()), 3),
        "model": "Soft-voting ensemble: RandomForest(400 trees) + GradientBoosting(250 stages)",
        "accuracy": round(float(accuracy_score(y_test, pred)), 4),
        "precision": round(float(precision_score(y_test, pred)), 4),
        "recall": round(float(recall_score(y_test, pred)), 4),
        "f1": round(float(f1_score(y_test, pred)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, proba)), 4),
        "average_precision": round(float(average_precision_score(y_test, proba)), 4),
        "brier": round(float(brier_score_loss(y_test, proba)), 4),
        "cv_roc_auc_mean": round(float(cv_scores.mean()), 4),
        "cv_roc_auc_std": round(float(cv_scores.std()), 4),
        "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "roc_curve": {"fpr": [round(float(x), 4) for x in fpr[idx]], "tpr": [round(float(x), 4) for x in tpr[idx]]},
        "feature_importance": imp,
        "threshold_sweep": sweep,
        "features": PARAM_KEYS,
    }

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "features": PARAM_KEYS, "trained_at": metrics["trained_at"]},
                MODEL_DIR / "water_model.joblib")
    (MODEL_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2))

    print(f"accuracy {metrics['accuracy']}  precision {metrics['precision']}  "
          f"recall {metrics['recall']}  f1 {metrics['f1']}  roc_auc {metrics['roc_auc']}")
    print(f"5-fold CV ROC-AUC {metrics['cv_roc_auc_mean']} +/- {metrics['cv_roc_auc_std']}")
    print("confusion:", metrics["confusion"])
    print("top features:", ", ".join(f"{r['key']}={r['importance']:.3f}" for r in imp[:5]))


if __name__ == "__main__":
    main()
