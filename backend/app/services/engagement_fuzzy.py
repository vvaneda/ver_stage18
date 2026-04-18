from __future__ import annotations

from dataclasses import dataclass
from itertools import product


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def tri(z: float, a: float, b: float, c: float) -> float:
    if z <= a or z >= c:
        return 0.0
    if z == b:
        return 1.0
    if a < z < b:
        return (z - a) / (b - a)
    return (c - z) / (c - b)


def trap(z: float, a: float, b: float, c: float, d: float) -> float:
    if z <= a or z >= d:
        return 0.0
    if b <= z <= c:
        return 1.0
    if a < z < b:
        return (z - a) / (b - a)
    return (d - z) / (d - c)


def mu_low(x: float) -> float:
    value = clamp01(x)
    if value <= 0.20:
        return 1.0
    if value < 0.45:
        return (0.45 - value) / 0.25
    return 0.0


def mu_medium(x: float) -> float:
    value = clamp01(x)
    if value <= 0.30 or value >= 0.70:
        return 0.0
    if value < 0.50:
        return (value - 0.30) / 0.20
    return (0.70 - value) / 0.20


def mu_high(x: float) -> float:
    value = clamp01(x)
    if value <= 0.55:
        return 0.0
    if value < 0.75:
        return (value - 0.55) / 0.20
    return 1.0


def fuzzify_input(x: float) -> dict[str, float]:
    return {
        "low": mu_low(x),
        "medium": mu_medium(x),
        "high": mu_high(x),
    }


def output_membership(term: str, z: float) -> float:
    if term == "very_low":
        return trap(z, 0, 0, 10, 25)
    if term == "low":
        return tri(z, 15, 30, 45)
    if term == "medium":
        return tri(z, 40, 55, 70)
    if term == "high":
        return tri(z, 65, 80, 90)
    if term == "very_high":
        return trap(z, 85, 95, 100, 100)
    return 0.0


@dataclass(frozen=True)
class FuzzyRule:
    b_term: str
    c_term: str
    e_term: str
    out_term: str


def _default_out_term(b_term: str, c_term: str, e_term: str) -> str:
    score_map = {"low": 0.0, "medium": 1.0, "high": 2.0}
    weighted = score_map[b_term] + (1.3 * score_map[c_term]) + (0.9 * score_map[e_term])
    if weighted < 1.7:
        return "very_low"
    if weighted < 3.0:
        return "low"
    if weighted < 4.2:
        return "medium"
    if weighted < 5.1:
        return "high"
    return "very_high"


def _build_rules() -> list[FuzzyRule]:
    rules: list[FuzzyRule] = []
    for b_term, c_term, e_term in product(("low", "medium", "high"), repeat=3):
        out = _default_out_term(b_term, c_term, e_term)
        low_count = int(b_term == "low") + int(c_term == "low") + int(e_term == "low")
        if low_count >= 2:
            out = "low"
        if b_term == "low" and c_term == "low" and e_term == "low":
            out = "very_low"
        rules.append(FuzzyRule(b_term=b_term, c_term=c_term, e_term=e_term, out_term=out))

    # Ключевые правила из постановки задачи.
    overrides = {
        ("high", "high", "high"): "very_high",
        ("high", "high", "medium"): "high",
        ("medium", "high", "medium"): "high",
        ("high", "medium", "high"): "high",
        ("medium", "medium", "medium"): "medium",
        ("low", "high", "medium"): "medium",
        ("high", "low", "high"): "medium",
        ("low", "low", "high"): "low",
        ("low", "low", "low"): "very_low",
    }

    patched: list[FuzzyRule] = []
    for item in rules:
        out_term = overrides.get((item.b_term, item.c_term, item.e_term), item.out_term)
        patched.append(FuzzyRule(item.b_term, item.c_term, item.e_term, out_term))
    return patched


RULE_BASE: tuple[FuzzyRule, ...] = tuple(_build_rules())


def mamdani_inference(b_value: float, c_value: float, e_value: float) -> float:
    b_fuzzy = fuzzify_input(b_value)
    c_fuzzy = fuzzify_input(c_value)
    e_fuzzy = fuzzify_input(e_value)

    aggregated: dict[int, float] = {z: 0.0 for z in range(0, 101)}

    for rule in RULE_BASE:
        truth = min(
            b_fuzzy[rule.b_term],
            c_fuzzy[rule.c_term],
            e_fuzzy[rule.e_term],
        )
        if truth <= 0:
            continue

        for z in aggregated:
            out_mu = output_membership(rule.out_term, float(z))
            implied = min(truth, out_mu)
            aggregated[z] = max(aggregated[z], implied)

    denominator = sum(aggregated.values())
    if denominator <= 0:
        return 0.0

    numerator = sum(float(z) * mu for z, mu in aggregated.items())
    return max(0.0, min(100.0, numerator / denominator))
