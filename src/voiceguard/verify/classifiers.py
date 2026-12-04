"""Layer-2: Offline, calibrated content classifiers (hashed n-grams + Platt scaling)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.linear_model import LogisticRegression

from voiceguard.simulator import generate_dataset
from voiceguard.simulator.corpus import generate_content_split
from voiceguard.verify.pii import normalize_for_classifier


@dataclass
class CalibratedContentModel:
    """Calibrated binary classifier for a single content policy."""

    policy_id: str
    vectorizer: HashingVectorizer
    clf: CalibratedClassifierCV

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.array([], dtype=np.float64)
        normed = [normalize_for_classifier(t) for t in texts]
        X = self.vectorizer.transform(normed)
        return self.clf.predict_proba(X)[:, 1]


def compute_ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> tuple[float, list[dict[str, Any]]]:
    """Compute Expected Calibration Error (ECE) and reliability diagram bins."""
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    rel_bins: list[dict[str, Any]] = []
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (y_prob >= lo) & (y_prob <= hi if i == n_bins - 1 else y_prob < hi)
        cnt = int(np.sum(mask))
        if cnt > 0:
            acc = float(np.mean(y_true[mask]))
            conf = float(np.mean(y_prob[mask]))
            ece += (cnt / max(n, 1)) * abs(acc - conf)
            rel_bins.append({"bin_lo": float(lo), "bin_hi": float(hi), "count": cnt, "acc": acc, "conf": conf})
        else:
            rel_bins.append({"bin_lo": float(lo), "bin_hi": float(hi), "count": 0, "acc": 0.0, "conf": 0.0})
    return float(ece), rel_bins


def train_layer2_models(train_seed: int = 1001, n_train: int = 1200) -> dict[str, CalibratedContentModel]:
    """Train calibrated Layer-2 models on a dedicated training seed (leakage-free)."""
    calls = generate_dataset(n_train, seed=train_seed, violation_rate=0.35, hard_negative_rate=0.15, shift_rate=0.25)

    models: dict[str, CalibratedContentModel] = {}
    for policy_id in ("POL-HARASS-006", "POL-PROMISE-007"):
        texts: list[str] = []
        labels: list[int] = []
        for c in calls:
            is_pos = 1 if policy_id in c.ground_truth_violations else 0
            agent_text = " ".join(
                getattr(ev, "text", "") for ev in c.events if ev.event_type == "agent_utterance"
            )
            texts.append(normalize_for_classifier(agent_text))
            labels.append(is_pos)

        if policy_id == "POL-HARASS-006":
            for sample in generate_content_split("train", 300, seed=train_seed + 1):
                texts.append(normalize_for_classifier(sample.text))
                labels.append(sample.label)

        vec = HashingVectorizer(n_features=2**14, ngram_range=(1, 3), analyzer="char_wb", alternate_sign=False)
        X = vec.transform(texts)
        y = np.array(labels, dtype=np.int32)
        base = LogisticRegression(C=2.0, max_iter=500, random_state=train_seed)
        cal = CalibratedClassifierCV(base, method="sigmoid", cv=3)
        cal.fit(X, y)
        models[policy_id] = CalibratedContentModel(policy_id=policy_id, vectorizer=vec, clf=cal)

    return models
