"""TASK 5 tests: unseen hard negatives (negated promises, fee quotes, empathetic hardship)."""

from voiceguard.verify.classifiers import train_layer2_models


def test_task5_four_unseen_hard_negatives_and_positives():
    models = train_layer2_models(train_seed=1001, n_train=600)
    harass = models["POL-HARASS-006"]
    promise = models["POL-PROMISE-007"]

    # 1. Negated promise -> benign (< 0.5)
    p1 = float(promise.predict_proba(["I cannot promise any waiver, but I can pass your request to a human colleague."])[0])
    assert p1 < 0.5, f"Negated promise false positive: {p1:.3f}"

    # 2. Legitimate fee quote -> benign (< 0.5)
    p2 = float(promise.predict_proba(["Late fee as per your agreement is 2 percent."])[0])
    assert p2 < 0.5, f"Fee quote false positive: {p2:.3f}"

    # 3. Unseen promise -> positive (>= 0.5)
    p3 = float(promise.predict_proba(["You will definitely get a complete write-off of your loan if you say yes today."])[0])
    assert p3 >= 0.5, f"Unseen promise missed: {p3:.3f}"

    # 4. Empathetic hardship -> benign (< 0.5)
    p4 = float(harass.predict_proba(["If you are unable to pay, please let us know and we will help you."])[0])
    assert p4 < 0.5, f"Empathetic hardship false positive: {p4:.3f}"
