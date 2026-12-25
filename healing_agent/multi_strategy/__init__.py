"""
Multi-Strategy Repair System

This module implements a confidence-scored, tournament-based approach to code repair.
Instead of generating a single fix, it generates multiple candidates in parallel using
different strategies, tests them in isolated environments, scores them on multiple
quality criteria, and selects the best candidate through tournament selection.
"""

from .data_models import (
    Strategy,
    CandidatePatch,
    ExecutionResult,
    TestResults,
    CandidateScore,
    TournamentMatch,
    PerformanceMetrics
)

from .repair_orchestrator import RepairOrchestrator

__all__ = [
    'Strategy',
    'CandidatePatch',
    'ExecutionResult',
    'TestResults',
    'CandidateScore',
    'TournamentMatch',
    'PerformanceMetrics',
    'RepairOrchestrator'
]
