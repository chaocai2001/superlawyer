from __future__ import annotations

from app.services.crew_runner import CrewRunner
from app.services.rule_loader import RulePackLoader


def build_runner(rule_pack_path: str) -> CrewRunner:
    loader = RulePackLoader(rule_pack_path)
    return CrewRunner(loader.list_rules())
