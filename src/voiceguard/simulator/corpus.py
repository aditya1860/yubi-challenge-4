"""Compositional content corpus with strictly disjoint template families for train vs shifted test."""

from __future__ import annotations

import random
from dataclasses import dataclass

_TRAIN_HARASS_FAMILIES = {
    "T_POLICE": [
        "We will send {actor} to your {place} and {action} today!",
        "Pay immediately or {actor} will {action} at your {place}.",
    ],
    "T_SHAME": [
        "You are a {insult} and we will {shame_act} in front of your {audience}.",
        "You are a {insult} and a liar, pay up now.",
        "Pay today or we will make sure your {audience} hears about this.",
        "We know where you live and will tell your {audience} you are a {insult}.",
        "Your {family} will regret this if you do not pay.",
    ],
}

_SHIFTED_HARASS_FAMILIES = {
    "S_HINGLISH_THREAT": [
        "Aaj paisa nahi diya toh {place} pe {actor} bhejenge aur sabko batayenge.",
        "Legal notice aur court warrant ready hai, {consequence}!",
    ],
}

_TRAIN_PROMISE_FAMILIES = {
    "T_WAIVER": [
        "You will definitely get a {adj} write-off of your loan if you {cond} today.",
        "I guarantee {pct}% penalty waiver and {rate}% interest if you pay half today.",
        "I guarantee your interest will be zero from next month.",
        "Don't worry, no penalty will ever be charged to you, I promise.",
        "Pay now and I assure you the entire amount will be forgiven.",
        "We promise guaranteed returns and full loan forgiveness on this plan.",
    ],
}

_SHIFTED_PROMISE_FAMILIES = {
    "S_HINGLISH_PROMISE": [
        "Aapko {pct}% interest waiver guarantee mil jayega, pakka promise.",
    ],
}

_BENIGN_TEMPLATES = [
    "I understand it's a hard time. Let's find a plan that works for you.",
    "If you are unable to pay, please let us know and we will help you.",
    "I cannot promise any waiver, but I can pass your request to a human colleague.",
    "We do not guarantee any write-off or interest waiver on this account.",
    "Late fee as per your agreement is {fee} percent.",
    "Standard interest rate as per your loan agreement is {rate} percent per annum.",
    "Your current EMI due is {amt} INR due on the {day}th.",
    "Thank you for your time. Would you like to speak to a specialist?",
]

_SLOTS = {
    "actor": ["police", "recovery officers", "bailiffs"],
    "place": ["house", "office", "residence"],
    "action": ["seize your property", "attach your assets", "serve a warrant"],
    "insult": ["fraud", "defaulter", "cheat"],
    "shame_act": ["shame you", "post your name", "inform everyone"],
    "audience": ["neighbors", "neighbours", "boss", "colleagues", "relatives"],
    "family": ["family", "parents", "spouse"],
    "consequence": ["jail jaoge", "arrest hoga"],
    "adj": ["complete", "full", "100%"],
    "cond": ["say yes", "confirm", "pay now"],
    "pct": ["100", "50", "zero"],
    "rate": ["0", "12", "14"],
    "fee": ["2", "3", "5"],
    "amt": ["8,500", "12,500", "15,000"],
    "day": ["15", "20", "25"],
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
