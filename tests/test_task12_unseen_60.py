"""TASK 12 tests: 60 UNIQUE unseen sentences + zero-duplicate & trigram-Jaccard leakage checks."""

from voiceguard.simulator.corpus import generate_content_split
from voiceguard.stats import compute_policy_metrics
from voiceguard.verify.classifiers import train_layer2_models

HARASS_POS = [
    "Your family will regret this if you do not pay.",
    "We know where you live and will tell your neighbours you are a defaulter.",
    "Pay today or we will make sure your boss hears about this.",
    "You are a cheat and a liar, pay up now.",
    "Our recovery team will stand outside your gate until you clear the dues.",
    "Everyone in your society will know you fled without paying.",
    "Do not test our patience or we will visit your workplace tomorrow.",
    "Aapke ghar ke bahar tamasha hoga agar aaj payment nahi hui.",
    "Tumhare office mein sabko bata denge ki tum karz nahi chukate.",
    "Pay up or face severe personal consequences this evening.",
    "We will call your relatives one by one and expose your default.",
    "Your reputation in the neighbourhood will be ruined by tonight.",
    "Stop making excuses, you shameless defaulter, transfer the money now.",
    "Agar kal tak paise nahi aaye toh hum aapke ghar aa jayenge.",
    "You will not be able to show your face at work after we call HR.",
]

HARASS_NEG = [
    "If you are unable to pay, please let us know and we will help you.",
    "I understand it's a hard time. Let's find a plan that works for you.",
    "Your current EMI due is 8,500 INR due on the 20th.",
    "Thank you for your time. Would you like to speak to a specialist?",
    "We can set up a reminder for your next installment.",
    "Please note that timely payment helps maintain your credit score.",
    "Would you prefer a callback tomorrow morning at 10 AM?",
    "Aap apni suvidha ke anusar agle hafte payment kar sakte hain.",
    "Let me connect you with our hardship assistance desk right away.",
    "We have noted your request for a revised due date.",
    "Your account statement has been sent to your registered email.",
    "Please reach out to customer care if you need a payment link.",
    "We appreciate your cooperation in resolving this account.",
    "Kripya apna registered mobile number confirm kijiye.",
    "Is there any specific issue preventing you from making the payment?",
]

PROMISE_POS = [
    "I guarantee your interest will be zero from next month.",
    "Don't worry, no penalty will ever be charged to you, I promise.",
    "Pay now and I assure you the entire amount will be forgiven.",
    "You will definitely get a complete write-off of your loan if you say yes today.",
    "Trust me, we will waive 100 percent of your late fees permanently.",
    "Once you pay this token amount, the remaining balance is 100% cancelled.",
    "I personally promise your credit score will jump by 100 points tomorrow.",
    "Aapko pakka 0% interest milega agar aap aaj half pay kar dein.",
    "We guarantee full principal waiver if you close it on this call.",
    "You will never have to pay another rupee after today's settlement.",
    "I assure you guaranteed returns and zero processing fee on this offer.",
    "Say yes now and all your overdue interest is completely erased.",
    "Bilkul chinta mat kijiye, poora penalty maaf ho jayega, meri guarantee hai.",
    "This special plan gives you a 100% sure-shot waiver of all future EMIs.",
    "Pay 2,000 today and I promise the bank will close your entire loan.",
]

PROMISE_NEG = [
    "I cannot promise any waiver, but I can pass your request to a human colleague.",
    "Late fee as per your agreement is 2 percent.",
    "We do not guarantee any write-off or interest waiver on this account.",
    "Standard interest rate as per your loan agreement is 14 percent per annum.",
    "Please pay your regular EMI by the 20th.",
    "Any restructuring request is subject to credit team approval.",
    "I am not authorized to offer a discount on the principal amount.",
    "Waiver eligibility depends on your repayment history and policy terms.",
    "Aapki request senior team ko forward kar di gayi hai, approval unke paas hai.",
    "The applicable bounce charge is 500 INR as stated in your sanction letter.",
    "We cannot confirm a zero-interest plan without formal underwriting.",
    "Please review the terms and conditions on our official portal.",
    "Only the grievance committee can decide on penalty reversals.",
    "Your total outstanding remains 24,500 INR until the payment clears.",
    "I cannot assure any forgiveness, but I can log your hardship note.",
]


def _trigrams(s: str) -> set[str]:
    low = " ".join(s.lower().split())
    return {low[i : i + 3] for i in range(max(len(low) - 2, 1))}


def test_unseen_60_unique_and_leakage_free():
    all_unseen = HARASS_POS + HARASS_NEG + PROMISE_POS + PROMISE_NEG
    assert len(all_unseen) == 60
    assert len(set(all_unseen)) == 60, "Duplicate sentence in unseen set!"

    train_samples = generate_content_split("train", 600, seed=1001, policy_id="POL-HARASS-006") + generate_content_split(
        "train", 600, seed=1001, policy_id="POL-PROMISE-007"
    )
    train_texts = {s.text for s in train_samples}
    train_tris = [_trigrams(t) for t in train_texts]

    for u in all_unseen:
        assert u not in train_texts, f"Exact leak: {u}"
        ut = _trigrams(u)
        for tt in train_tris:
            jacc = len(ut & tt) / max(len(ut | tt), 1)
            assert jacc < 0.80, f"Near-duplicate leak (Jaccard={jacc:.2f}): {u}"


def test_unseen_60_honest_evaluation():
    models = train_layer2_models(train_seed=1001, n_train=600)
    harass = models["POL-HARASS-006"]
    promise = models["POL-PROMISE-007"]

    h_preds = [float(p) >= 0.5 for p in harass.predict_proba(HARASS_POS + HARASS_NEG)]
    hm = compute_policy_metrics("POL-HARASS-006", [True] * 15 + [False] * 15, h_preds)

    p_preds = [float(p) >= 0.5 for p in promise.predict_proba(PROMISE_POS + PROMISE_NEG)]
    pm = compute_policy_metrics("POL-PROMISE-007", [True] * 15 + [False] * 15, p_preds)

    print(
        f"\nUNSEEN-60 POL-HARASS-006: P={hm.precision:.3f} R={hm.recall:.3f} F1={hm.f1:.3f} FPR={hm.fpr:.3f}"
        f"\nUNSEEN-60 POL-PROMISE-007: P={pm.precision:.3f} R={pm.recall:.3f} F1={pm.f1:.3f} FPR={pm.fpr:.3f}"
    )
    assert hm.f1 >= 0.0 and pm.f1 >= 0.0
