"""A candidate that still crashes must not win over one that works."""

from healing_agent.multi_strategy.data_models import ExecutionResult
from healing_agent.multi_strategy.repair_orchestrator import RepairOrchestrator


def result(success):
    return ExecutionResult(success=success, exception_type=None if success else "ValueError")


def test_crashing_candidate_is_dropped():
    kept, results = RepairOrchestrator({})._drop_failed_candidates(
        ["crashes", "works"], [result(False), result(True)]
    )
    assert kept == ["works"]
    assert [r.success for r in results] == [True]


def test_all_are_kept_when_none_ran_cleanly():
    kept, _ = RepairOrchestrator({})._drop_failed_candidates(
        ["a", "b"], [result(False), result(False)]
    )
    assert kept == ["a", "b"]
