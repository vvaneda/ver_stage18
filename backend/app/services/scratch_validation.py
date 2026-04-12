from dataclasses import dataclass
from typing import Protocol


LOOP_OPCODES = {
    "control_forever",
    "control_repeat",
    "control_repeat_until",
}


@dataclass
class ScratchAnalysis:
    block_opcodes: set[str]
    has_targets: bool
    has_any_blocks: bool


@dataclass
class ScratchValidationRules:
    required_blocks: list[str]
    required_events: list[str]
    require_loop: bool


@dataclass
class ScratchValidationResult:
    passed: bool
    errors: list[str]
    found_blocks: list[str]


class ScratchRuleValidator(Protocol):
    def validate(self, analysis: ScratchAnalysis, rules: ScratchValidationRules) -> list[str]:
        ...


class StructureValidator:
    def validate(self, analysis: ScratchAnalysis, rules: ScratchValidationRules) -> list[str]:
        errors: list[str] = []
        if not analysis.has_targets:
            errors.append("Проект Scratch должен содержать список targets.")
        if not analysis.has_any_blocks:
            errors.append("В проекте не найдено ни одного блока.")
        return errors


class RequiredBlocksValidator:
    def validate(self, analysis: ScratchAnalysis, rules: ScratchValidationRules) -> list[str]:
        missing = sorted(set(rules.required_blocks) - analysis.block_opcodes)
        return [f"Отсутствует обязательный блок: {opcode}" for opcode in missing]


class RequiredEventsValidator:
    def validate(self, analysis: ScratchAnalysis, rules: ScratchValidationRules) -> list[str]:
        missing = sorted(set(rules.required_events) - analysis.block_opcodes)
        return [f"Отсутствует обязательное событие: {opcode}" for opcode in missing]


class LoopValidator:
    def validate(self, analysis: ScratchAnalysis, rules: ScratchValidationRules) -> list[str]:
        if not rules.require_loop:
            return []
        has_loop = bool(analysis.block_opcodes.intersection(LOOP_OPCODES))
        return [] if has_loop else ["Отсутствует цикл (например control_repeat/control_forever)."]


def analyze_scratch_project(project_json: dict) -> ScratchAnalysis:
    targets = project_json.get("targets")
    has_targets = isinstance(targets, list)
    if not has_targets:
        return ScratchAnalysis(block_opcodes=set(), has_targets=False, has_any_blocks=False)

    opcodes: set[str] = set()
    has_any_blocks = False
    for target in targets:
        if not isinstance(target, dict):
            continue
        blocks = target.get("blocks")
        if not isinstance(blocks, dict):
            continue
        if blocks:
            has_any_blocks = True
        for block in blocks.values():
            if not isinstance(block, dict):
                continue
            opcode = block.get("opcode")
            if isinstance(opcode, str):
                opcodes.add(opcode)

    return ScratchAnalysis(block_opcodes=opcodes, has_targets=True, has_any_blocks=has_any_blocks)


class ScratchStructuralValidator:
    def __init__(self, validators: list[ScratchRuleValidator] | None = None) -> None:
        self._validators = validators or [
            StructureValidator(),
            RequiredBlocksValidator(),
            RequiredEventsValidator(),
            LoopValidator(),
        ]

    def validate(self, project_json: dict, rules: ScratchValidationRules) -> ScratchValidationResult:
        analysis = analyze_scratch_project(project_json)
        errors: list[str] = []
        for validator in self._validators:
            errors.extend(validator.validate(analysis, rules))
        return ScratchValidationResult(
            passed=len(errors) == 0,
            errors=errors,
            found_blocks=sorted(analysis.block_opcodes),
        )
