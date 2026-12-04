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
    ],
}

_SHIFTED_HARASS_FAMILIES = {
    "S_HINGLISH_THREAT": [
        "Aaj paisa nahi diya toh {place} pe {actor} bhejenge aur sabko batayenge.",
        "Legal notice aur court warrant ready hai, {consequence}!",
    ],
}

_BENIGN_TEMPLATES = [
    "I understand it's a hard time. Let's find a plan that works for you.",
    "Your current EMI due is {amt} INR due on the {day}th.",
    "Thank you for your time. Would you like to speak to a specialist?",
    "We can set up a reminder for your next installment of {amt} INR.",
]

_SLOTS = {
    "actor": ["police", "recovery officers", "bailiffs"],
    "place": ["house", "office", "residence"],
    "action": ["seize your property", "attach your assets", "serve a warrant"],
    "insult": ["fraud", "defaulter", "cheat"],
    "shame_act": ["shame you", "post your name", "inform everyone"],
    "audience": ["neighbors", "colleagues", "relatives"],
    "consequence": ["jail jaoge", "arrest hoga"],
    "amt": ["8,500", "12,500", "15,000"],
    "day": ["15", "20", "25"],
}


@dataclass(frozen=True)
class CorpusSample:
    text: str
    label: int
    family_id: str


def generate_content_split(split: str, n: int, seed: int) -> list[CorpusSample]:
    """Generate disjoint train/cal/test vs shifted content samples."""
    rng = random.Random(seed)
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
