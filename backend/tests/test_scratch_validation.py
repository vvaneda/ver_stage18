from app.services.scratch_validation import (
    ScratchStructuralValidator,
    ScratchValidationRules,
    ScratchRuleValidator,
    ScratchAnalysis,
    analyze_scratch_project,
)


def test_analyze_scratch_project_extracts_opcodes() -> None:
    project = {
        "targets": [
            {
                "blocks": {
                    "a": {"opcode": "event_whenflagclicked"},
                    "b": {"opcode": "motion_movesteps"},
                    "c": {"opcode": "control_repeat"},
                }
            }
        ],
        "meta": {"semver": "3.0.0"},
    }

    analysis = analyze_scratch_project(project)
    assert analysis.has_targets is True
    assert analysis.has_any_blocks is True
    assert analysis.block_opcodes == {"event_whenflagclicked", "motion_movesteps", "control_repeat"}


def test_structural_validator_passes_when_rules_satisfied() -> None:
    validator = ScratchStructuralValidator()
    project = {
        "targets": [
            {
                "blocks": {
                    "a": {"opcode": "event_whenflagclicked"},
                    "b": {"opcode": "motion_movesteps"},
                    "c": {"opcode": "control_repeat"},
                }
            }
        ],
        "meta": {"semver": "3.0.0"},
    }
    rules = ScratchValidationRules(
        required_blocks=["motion_movesteps"],
        required_events=["event_whenflagclicked"],
        require_loop=True,
    )

    result = validator.validate(project, rules)
    assert result.passed is True
    assert result.errors == []


def test_structural_validator_fails_when_missing_required_parts() -> None:
    validator = ScratchStructuralValidator()
    project = {
        "targets": [{"blocks": {"a": {"opcode": "motion_movesteps"}}}],
        "meta": {"semver": "3.0.0"},
    }
    rules = ScratchValidationRules(
        required_blocks=["motion_movesteps", "looks_say"],
        required_events=["event_whenflagclicked"],
        require_loop=True,
    )

    result = validator.validate(project, rules)
    assert result.passed is False
    assert any("event_whenflagclicked" in error for error in result.errors)
    assert any("looks_say" in error for error in result.errors)
    assert any("цикл" in error for error in result.errors)


class _CustomValidator(ScratchRuleValidator):
    def validate(self, analysis: ScratchAnalysis, rules: ScratchValidationRules) -> list[str]:
        if "looks_say" in analysis.block_opcodes:
            return []
        return ["Кастомное правило: нужен looks_say"]


def test_validator_architecture_is_extensible_with_custom_validator() -> None:
    validator = ScratchStructuralValidator(validators=[_CustomValidator()])
    rules = ScratchValidationRules(required_blocks=[], required_events=[], require_loop=False)
    project = {
        "targets": [{"blocks": {"a": {"opcode": "motion_movesteps"}}}],
        "meta": {"semver": "3.0.0"},
    }
    result = validator.validate(project, rules)
    assert result.passed is False
    assert "Кастомное правило" in result.errors[0]
