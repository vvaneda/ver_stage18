from app.services.engagement_fuzzy import (
    RULE_BASE,
    mamdani_inference,
    mu_high,
    mu_low,
    mu_medium,
    trap,
    tri,
)


def test_membership_functions_match_spec() -> None:
    assert mu_low(0.1) == 1.0
    assert round(mu_low(0.3), 3) == round((0.45 - 0.3) / 0.25, 3)
    assert mu_low(0.6) == 0.0

    assert mu_medium(0.2) == 0.0
    assert round(mu_medium(0.4), 3) == round((0.4 - 0.3) / 0.2, 3)
    assert round(mu_medium(0.6), 3) == round((0.7 - 0.6) / 0.2, 3)
    assert mu_medium(0.8) == 0.0

    assert mu_high(0.5) == 0.0
    assert round(mu_high(0.65), 3) == round((0.65 - 0.55) / 0.2, 3)
    assert mu_high(0.9) == 1.0


def test_tri_and_trap_helpers() -> None:
    assert tri(30, 15, 30, 45) == 1.0
    assert tri(15, 15, 30, 45) == 0.0
    assert trap(5, 0, 0, 10, 25) == 1.0
    assert trap(26, 0, 0, 10, 25) == 0.0


def test_rule_base_contains_27_rules_and_key_rule() -> None:
    assert len(RULE_BASE) == 27
    assert any(
        rule.b_term == "high" and rule.c_term == "high" and rule.e_term == "high" and rule.out_term == "very_high"
        for rule in RULE_BASE
    )


def test_mamdani_defuzzification_monotonic_profile() -> None:
    low = mamdani_inference(0.1, 0.2, 0.2)
    medium = mamdani_inference(0.5, 0.5, 0.5)
    high = mamdani_inference(0.9, 0.9, 0.9)

    assert 0 <= low <= 100
    assert 0 <= medium <= 100
    assert 0 <= high <= 100
    assert low < medium < high


def test_cognitive_priority_not_hidden_by_game_activity() -> None:
    low_c_high_e = mamdani_inference(0.8, 0.2, 0.9)
    balanced = mamdani_inference(0.8, 0.7, 0.8)

    assert low_c_high_e < balanced
