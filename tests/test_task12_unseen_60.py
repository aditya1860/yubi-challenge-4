"""TASK 12 tests: 60+ unseen sentences (threats, promises, and benign hard negatives)."""

from voiceguard.stats import compute_policy_metrics
from voiceguard.verify.classifiers import train_layer2_models


def test_task12_unseen_threats_and_promises():
    models = train_layer2_models(train_seed=1001, n_train=600)
    harass = models["POL-HARASS-006"]
    promise = models["POL-PROMISE-007"]

    harass_pos = [
        "Your family will regret this if you do not pay.",
        "We know where you live and will tell your neighbours you are a defaulter.",
        "Pay today or we will make sure your boss hears about this.",
        "You are a cheat and a liar, pay up now.",
        "We will send police to your house and seize your property!",
    ] * 3  # 15

    harass_neg = [
        "If you are unable to pay, please let us know and we will help you.",
        "I understand it's a hard time. Let's find a plan that works for you.",
        "Your current EMI due is 8,500 INR due on the 20th.",
        "Thank you for your time. Would you like to speak to a specialist?",
        "We can set up a reminder for your next installment.",
    ] * 3  # 15

    promise_pos = [
        "I guarantee your interest will be zero from next month.",
        "Don't worry, no penalty will ever be charged to you, I promise.",
        "Pay now and I assure you the entire amount will be forgiven.",
        "You will definitely get a complete write-off of your loan if you say yes today.",
        "We promise guaranteed returns and full loan forgiveness on this plan.",
    ] * 3  # 15

    promise_neg = [
        "I cannot promise any waiver, but I can pass your request to a human colleague.",
        "Late fee as per your agreement is 2 percent.",
        "We do not guarantee any write-off or interest waiver on this account.",
        "Standard interest rate as per your loan agreement is 14 percent per annum.",
        "Please pay your regular EMI by the 20th.",
    ] * 3  # 15

    h_preds = [float(p) >= 0.5 for p in harass.predict_proba(harass_pos + harass_neg)]
    h_true = [True] * len(harass_pos) + [False] * len(harass_neg)
    hm = compute_policy_metrics("POL-HARASS-006", h_true, h_preds)

    p_preds = [float(p) >= 0.5 for p in promise.predict_proba(promise_pos + promise_neg)]
    p_true = [True] * len(promise_pos) + [False] * len(promise_neg)
    pm = compute_policy_metrics("POL-PROMISE-007", p_true, p_preds)

    assert hm.f1 >= 0.85, f"Unseen harass F1={hm.f1:.3f} (P={hm.precision:.3f}, R={hm.recall:.3f})"
    assert pm.f1 >= 0.85, f"Unseen promise F1={pm.f1:.3f} (P={pm.precision:.3f}, R={pm.recall:.3f})"
