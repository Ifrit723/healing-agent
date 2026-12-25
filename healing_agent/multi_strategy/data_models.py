"""
Data models for the multi-strategy repair system.
"""

from dataclasses import dataclass, field
from typing import Callable, Dict, Any, Optional, List


@dataclass
class Strategy:
    """
    Strategy definition for candidate generation.
    
    Attributes:
        name: Strategy identifier (e.g., "conservative", "creative", "focused")
        temperature: AI temperature parameter (0.0 to 1.0)
        prompt_modifier: Function to modify the base prompt
        model_params: Additional model-specific parameters
    """
    name: str
    temperature: float
    prompt_modifier: Callable[[str], str]
    model_params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CandidatePatch:
    """
    A single candidate patch with metadata.
    
    Attributes:
        code: The generated code
        strategy: Strategy used for generation
        generation_time: Time taken to generate (seconds)
        metadata: Additional metadata (model, tokens, etc.)
    """
    code: str
    strategy: Strategy
    generation_time: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TestResults:
    """
    Test execution results.
    
    Attributes:
        total: Total number of tests
        passed: Number of passed tests
        failed: Number of failed tests
        errors: Error messages from failed tests
    """
    total: int
    passed: int
    failed: int
    errors: List[str] = field(default_factory=list)


@dataclass
class ExecutionResult:
    """
    Execution result from subprocess.
    
    Attributes:
        success: True if execution completed without timeout
        exception_type: Exception type if raised
        exception_message: Exception message if raised
        return_value: Return value if successful
        stdout: Captured stdout
        stderr: Captured stderr
        execution_time: Time taken (seconds)
        test_results: Test results if tests available
    """
    success: bool
    exception_type: Optional[str] = None
    exception_message: Optional[str] = None
    return_value: Any = None
    stdout: str = ""
    stderr: str = ""
    execution_time: float = 0.0
    test_results: Optional[TestResults] = None


@dataclass
class CandidateScore:
    """
    Scoring breakdown for a candidate.
    
    Attributes:
        test_score: Test passage score (0.0 to 1.0)
        exception_score: Exception freedom score (0.0 to 1.0)
        similarity_score: Code similarity score (0.0 to 1.0)
        complexity_score: Complexity score (0.0 to 1.0)
        total_score: Weighted sum normalized to 0.0-1.0
        criterion_weights: Weights used for scoring
    """
    test_score: float
    exception_score: float
    similarity_score: float
    complexity_score: float
    total_score: float
    criterion_weights: Dict[str, float] = field(default_factory=dict)


@dataclass
class TournamentMatch:
    """
    Record of a tournament match.
    
    Attributes:
        candidate_a: First candidate
        candidate_b: Second candidate
        score_a: Score of first candidate
        score_b: Score of second candidate
        winner: Winning candidate
        reason: Explanation of why winner was selected
    """
    candidate_a: CandidatePatch
    candidate_b: CandidatePatch
    score_a: CandidateScore
    score_b: CandidateScore
    winner: CandidatePatch
    reason: str


@dataclass
class PerformanceMetrics:
    """
    Performance metrics for repair execution.
    
    Attributes:
        total_time: Total repair time (seconds)
        generation_time: Time for candidate generation (seconds)
        execution_time: Time for candidate execution (seconds)
        scoring_time: Time for scoring (seconds)
        selection_time: Time for tournament selection (seconds)
        per_candidate_times: Candidate ID -> time mapping
    """
    total_time: float
    generation_time: float
    execution_time: float
    scoring_time: float
    selection_time: float
    per_candidate_times: Dict[str, float] = field(default_factory=dict)
