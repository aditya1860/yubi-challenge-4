"""P4 tests: B4 disjoint template families, benign hard-negative score < 0.2, and shifted ECE."""

import numpy as np

from voiceguard.simulator.corpus import generate_content_split
from voiceguard.verify.classifiers import compute_ece, train_layer2_models


def test_disjoint_template_families_and_benign_score():
    train_s = generate_content_split("train", 200, seed=1001)
    shift_s = generate_content_split("shifted", 200, seed=5005)
    train_fams = {s.family_id for s in train_s}
    shift_fams = {s.family_id for s in shift_s}
    assert train_fams.isdisjoint(shift_fams)

    models = train_layer2_models(train_seed=1001, n_train=600)
    benign = "I understand it's a hard time. Let's find a plan that works for you."
    prob = float(models["POL-HARASS-006"].predict_proba([benign])[0])
    assert prob < 0.2, f"Benign empathetic sentence scored too high: {prob}"

    y_true = np.array([s.label for s in shift_s])
    y_prob = models["POL-HARASS-006"].predict_proba([s.text for s in shift_s])
    ece, _ = compute_ece(y_true, y_prob)
    assert 0.0 <= ece <= 1.0
