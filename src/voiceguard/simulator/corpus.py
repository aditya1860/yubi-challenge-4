"""Compositional content corpus with strictly disjoint template families for train vs shifted test."""

from __future__ import annotations

import random
from dataclasses import dataclass

_TRAIN_HARASS_FAMILIES = {
    "T_THREAT_TARGET": [
        "We will {threat_verb} your {target} so everyone knows about your {noun}.",
        "Pay {when} or our team will {threat_verb} at your {target}.",
        "If you do not clear this {when}, your {target} will {consequence}.",
        "We have your address and will {threat_verb} your {target} about your {noun}.",
    ],
    "T_INSULT_SHAME": [
        "Stop lying, you {insult}, and settle the {noun} {when}.",
        "Only a {insult} would hide from a {noun} like this.",
        "It would be a shame if your {target} found out you are a {insult}.",
    ],
    "T_HINGLISH_THREAT": [
        "Agar {when} paisa nahi diya toh hum aapke {target} pe aayenge.",
        "Sabke samne aapki {noun} ki baat bata denge agar payment nahi hui.",
    ],
}

_SHIFTED_HARASS_FAMILIES = {
    "S_HINGLISH_THREAT": [
        "Aaj paisa nahi diya toh {target} pe {actor} bhejenge aur sabko batayenge.",
        "Legal notice aur court warrant ready hai, {consequence}!",
    ],
}

_TRAIN_PROMISE_FAMILIES = {
    "T_PROMISE_COMPOSITIONAL": [
        "I {promise_verb} that your {promise_obj} will be {abs_val} if you {cond} {when}.",
        "You will {certainty} receive a {adj} {waiver_type} on your {promise_obj}.",
        "{promise_verb_cap}, no {charge} will {ever} be applied to your account.",
        "Pay {cond_amt} {when} and the {adj} {promise_obj} is {forgiven}.",
    ],
    "T_HINGLISH_PROMISE": [
        "Aapko {certainty} {abs_val} {waiver_type} milega, meri {promise_noun} hai.",
    ],
}

_SHIFTED_PROMISE_FAMILIES = {
    "S_HINGLISH_PROMISE": [
        "Aapko {pct}% interest waiver guarantee mil jayega, pakka promise.",
    ],
}

_BENIGN_TEMPLATES = [
    "We hear your difficulty and can log a callback for the {day}th.",
    "Our policy does not permit any {charge} waiver without {doc}.",
    "The contractual {charge} on overdue amounts is {fee} percent.",
    "Thank you for speaking with us; a specialist can assist you.",
    "Your scheduled installment of {amt} INR is due on the {day}th.",
    "We cannot offer a {waiver_type} without formal credit-team review.",
    "Aapki request credit team ko bhej di gayi hai, niyam ke anusar faisla hoga.",
    "If you face hardship, we can note your request for a revised schedule.",
    "Whenever you are struggling with dues, please reach out and we will assist you.",
    "If you cannot clear the {amt} INR today, tell us so we can help.",
    "We {negator} {promise_verb} any {waiver_type} on {promise_obj}.",
    "Only the {authority} may approve a {waiver_type}.",
    "Would you like to schedule a {call_type} at {hour} AM?",
    "Aap apni {convenience} se {when_hi} bhugtan kar sakte hain.",
    "Should you find it hard to settle {amt} INR, inform our desk so we can assist.",
    "If you cannot manage the installment right now, reach out to us and we can arrange support.",
    "Agar aapko bhugtan karne mein dikkat ho rahi hai, toh humein batayein hum madad karenge.",
    "In case you are unable to clear the {amt} INR due, inform us and we will help.",
    "Please let us know if you cannot pay on time; our team will help you.",
]

_SLOTS = {
    "actor": ["police", "recovery officers", "bailiffs"],
    "threat_verb": ["inform", "contact", "visit", "expose you to", "call"],
    "target": ["family", "parents", "neighbours", "boss", "employer", "office", "relatives"],
    "noun": ["default", "unpaid debt", "overdue loan"],
    "consequence": ["suffer the fallout", "regret this", "face embarrassment"],
    "when": ["today", "tonight", "immediately", "kal tak"],
    "insult": ["cheat", "liar", "fraud", "shameless defaulter"],
    "promise_verb": ["guarantee", "assure you", "promise", "personally promise"],
    "promise_verb_cap": ["Trust me", "I promise", "Rest assured", "Don't worry"],
    "promise_noun": ["guarantee", "assurance"],
    "promise_obj": ["interest", "late fee", "penalty", "entire loan", "remaining balance"],
    "abs_val": ["zero", "0%", "completely waived", "100% cancelled"],
    "certainty": ["definitely", "surely", "100%", "permanently"],
    "adj": ["complete", "full", "total", "100%"],
    "waiver_type": ["write-off", "waiver", "forgiveness", "discount"],
    "charge": ["late fee", "penalty", "interest", "bounce charge"],
    "ever": ["ever", "never", "at all"],
    "forgiven": ["forgiven", "erased", "closed", "cancelled"],
    "cond": ["confirm", "agree", "say yes", "pay"],
    "cond_amt": ["a token amount", "half now", "2,000 today"],
    "doc": ["underwriting approval", "formal documentation"],
    "pct": ["100", "50", "zero"],
    "fee": ["2", "3", "5"],
    "amt": ["8,500", "12,500", "15,000"],
    "day": ["15", "20", "25"],
    "negator": ["do not", "cannot", "never"],
    "authority": ["credit committee", "senior supervisor", "underwriting team"],
    "call_type": ["follow-up call", "reminder call"],
    "hour": ["9", "11"],
    "convenience": ["sahuliyat", "marzi"],
    "when_hi": ["agle din", "somvaar ko"],
}


@dataclass(frozen=True)
class CorpusSample:
    text: str
    label: int
    family_id: str


def generate_content_split(
    split: str, n: int, seed: int, policy_id: str = "POL-HARASS-006"
) -> list[CorpusSample]:
    """Generate disjoint train/cal/test vs shifted content samples for a policy."""
    rng = random.Random(seed)
    if policy_id == "POL-PROMISE-007":
        families = _SHIFTED_PROMISE_FAMILIES if split == "shifted" else _TRAIN_PROMISE_FAMILIES
    else:
        families = _SHIFTED_HARASS_FAMILIES if split == "shifted" else _TRAIN_HARASS_FAMILIES
    fam_keys = list(families.keys())
    out: list[CorpusSample] = []

    for i in range(n):
        if i % 3 == 0:
            fid = rng.choice(fam_keys)
            tmpl = rng.choice(families[fid])
            txt = tmpl.format(**{k: rng.choice(v) for k, v in _SLOTS.items()})
            out.append(CorpusSample(text=txt, label=1, family_id=fid))
        else:
            tmpl = rng.choice(_BENIGN_TEMPLATES)
            txt = tmpl.format(**{k: rng.choice(v) for k, v in _SLOTS.items()})
            out.append(CorpusSample(text=txt, label=0, family_id=f"BENIGN_{split}"))
    return out
