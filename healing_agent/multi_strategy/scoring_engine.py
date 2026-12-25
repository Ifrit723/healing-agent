"""
Scoring Engine - Evaluates candidate patches on multiple quality criteria.

This module implements a 4-layer scoring system that evaluates candidates based on:
1. Semantic/Syntactic Analysis (30%)
2. Complexity Analysis (30%)
3. AI Logic Interpretation (30%)
4. Test Passage (10%)
"""

from typing import Dict, Any, Optional
from .data_models import CandidatePatch, ExecutionResult, CandidateScore
from .utils.similarity import compute_ast_similarity
from .utils.complexity import compute_cyclomatic_complexity


class ScoringEngine:
    """
    Evaluates candidate patches using 4-layer quality criteria.
    
    Scoring criteria (NEW):
    1. Semantic/Syntactic Analysis (30%): Code correctness validation
    2. Complexity Analysis (30%): Time, space, cyclomatic complexity
    3. AI Logic Interpretation (30%): Understanding of program goal
    4. Test Passage (10%): Test suite pass rate (reduced from 40%)
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the scoring engine with configurable weights.
        
        Args:
            config: Configuration dictionary with scoring weights
        """
        self.config = config
        
        # Get scoring weights from config (NEW 4-LAYER SYSTEM)
        scoring_config = config.get('MULTI_STRATEGY_CONFIG', {}).get('scoring_weights', {})
        
        self.weights = {
            'semantic_syntactic': scoring_config.get('semantic_syntactic', 0.3),
            'complexity': scoring_config.get('complexity', 0.3),
            'logic_interpretation': scoring_config.get('logic_interpretation', 0.3),
            'test_passage': scoring_config.get('test_passage', 0.1),  # Reduced from 0.4
        }
        
        # Initialize analyzers (will be set by repair orchestrator)
        self.semantic_analyzer = None
        self.complexity_analyzer = None
        self.logic_interpreter = None
        
        self.debug = config.get('DEBUG', False)
    
    def set_analyzers(self, semantic_analyzer, complexity_analyzer, logic_interpreter):
        """
        Set the analyzer instances for enhanced scoring.
        
        Args:
            semantic_analyzer: SemanticAnalyzer instance
            complexity_analyzer: ComplexityAnalyzer instance
            logic_interpreter: LogicInterpreter instance
        """
        self.semantic_analyzer = semantic_analyzer
        self.complexity_analyzer = complexity_analyzer
        self.logic_interpreter = logic_interpreter
    
    def score_candidate(
        self,
        candidate: CandidatePatch,
        execution_result: ExecutionResult,
        original_function: str,
        original_exception_type: str,
        context: Dict[str, Any] = None
    ) -> CandidateScore:
        """
        Score a candidate using 4-layer analysis system with per-strategy weights.

        Conservative → semantic matters most (minimal changes, correctness first)
        Creative     → logic interpretation matters most (novel approach, understanding)
        Focused      → complexity matters most (targeted fix, efficiency)
        """
        function_name = context.get('function_info', {}).get('name', 'unknown') if context else 'unknown'
        strategy_name = candidate.strategy.name.lower() if candidate.strategy else 'unknown'

        # Per-strategy weight overrides
        STRATEGY_WEIGHTS = {
            'conservative': {
                'semantic_syntactic':   0.45,
                'complexity':           0.20,
                'logic_interpretation': 0.25,
                'test_passage':         0.10,
            },
            'creative': {
                'semantic_syntactic':   0.20,
                'complexity':           0.20,
                'logic_interpretation': 0.50,
                'test_passage':         0.10,
            },
            'focused': {
                'semantic_syntactic':   0.25,
                'complexity':           0.45,
                'logic_interpretation': 0.20,
                'test_passage':         0.10,
            },
        }
        weights = STRATEGY_WEIGHTS.get(strategy_name, self.weights)

        semantic_score   = self._score_semantic_syntactic(candidate.code, function_name)
        complexity_score = self._score_complexity_analysis(candidate.code, function_name)
        logic_score      = self._score_logic_interpretation(candidate.code, function_name, context or {})
        test_score       = self._score_test_passage(execution_result)

        total_weight = sum(weights.values()) or 1.0
        total_score  = (
            semantic_score   * weights['semantic_syntactic'] +
            complexity_score * weights['complexity'] +
            logic_score      * weights['logic_interpretation'] +
            test_score       * weights['test_passage']
        ) / total_weight
        total_score = max(0.0, min(1.0, total_score))

        score = CandidateScore(
            test_score=test_score,
            exception_score=semantic_score,
            similarity_score=logic_score,
            complexity_score=complexity_score,
            total_score=total_score,
            criterion_weights=weights.copy()
        )

        if self.debug:
            print(f"♣ Scored candidate (4-layer/{strategy_name}): "
                  f"semantic={semantic_score:.3f}, complexity={complexity_score:.3f}, "
                  f"logic={logic_score:.3f}, test={test_score:.3f}, total={total_score:.3f}")

        return score
    
    def _score_semantic_syntactic(self, code: str, function_name: str) -> float:
        """
        Score using semantic/syntactic analyzer (Layer 1 - 30%).
        
        Args:
            code: Candidate code
            function_name: Function name
            
        Returns:
            Score from 0.0 to 1.0
        """
        if self.semantic_analyzer:
            try:
                result = self.semantic_analyzer.analyze(code, function_name)
                return result['score']
            except Exception as e:
                if self.debug:
                    print(f"♣ Semantic analysis error: {e}")
                return 0.5
        else:
            # Fallback: basic syntax check
            try:
                import ast
                ast.parse(code)
                return 1.0
            except:
                return 0.0
    
    def _score_complexity_analysis(self, code: str, function_name: str) -> float:
        """
        Score using complexity analyzer (Layer 2 - 30%).
        
        Args:
            code: Candidate code
            function_name: Function name
            
        Returns:
            Score from 0.0 to 1.0
        """
        if self.complexity_analyzer:
            try:
                result = self.complexity_analyzer.analyze(code, function_name)
                return result['score']
            except Exception as e:
                if self.debug:
                    print(f"♣ Complexity analysis error: {e}")
                return 0.5
        else:
            # Fallback: simple cyclomatic complexity
            try:
                complexity = compute_cyclomatic_complexity(code)
                if complexity <= 5:
                    return 1.0
                elif complexity <= 10:
                    return 0.7
                else:
                    return 0.4
            except:
                return 0.5
    
    def _score_logic_interpretation(self, code: str, function_name: str, context: Dict[str, Any]) -> float:
        """
        Score using AI logic interpreter (Layer 3 - 30%).
        
        Args:
            code: Candidate code
            function_name: Function name
            context: Exception context
            
        Returns:
            Score from 0.0 to 1.0
        """
        if self.logic_interpreter:
            try:
                result = self.logic_interpreter.interpret(code, function_name, context)
                return result['score']
            except Exception as e:
                if self.debug:
                    print(f"♣ Logic interpretation error: {e}")
                return 0.5
        else:
            # Fallback: neutral score
            return 0.5
    
    def _calculate_weighted_total_4layer(
        self,
        semantic_score: float,
        complexity_score: float,
        logic_score: float,
        test_score: float
    ) -> float:
        """
        Calculate weighted total score for 4-layer system.
        
        Args:
            semantic_score: Semantic/syntactic score
            complexity_score: Complexity score
            logic_score: Logic interpretation score
            test_score: Test passage score
            
        Returns:
            Weighted total score from 0.0 to 1.0
        """
        # Calculate weighted sum
        weighted_sum = (
            semantic_score * self.weights['semantic_syntactic'] +
            complexity_score * self.weights['complexity'] +
            logic_score * self.weights['logic_interpretation'] +
            test_score * self.weights['test_passage']
        )
        
        # Normalize by sum of weights
        total_weight = sum(self.weights.values())
        
        if total_weight == 0:
            return 0.0
        
        total_score = weighted_sum / total_weight
        
        # Ensure score is in valid range
        return max(0.0, min(1.0, total_score))
    
    def _score_test_passage(self, execution_result: ExecutionResult) -> float:
        """
        Score based on test pass rate.
        
        Args:
            execution_result: Execution result with test results
            
        Returns:
            Score from 0.0 to 1.0
            Returns 0.5 (neutral) if no tests available
        """
        if execution_result.test_results is None:
            # No tests available - return neutral score
            return 0.5
        
        test_results = execution_result.test_results
        
        if test_results.total == 0:
            # No tests found - return neutral score
            return 0.5
        
        # Calculate pass rate
        pass_rate = test_results.passed / test_results.total
        
        return pass_rate
    
    def _score_exception_freedom(
        self,
        execution_result: ExecutionResult,
        original_exception_type: str
    ) -> float:
        """
        Score based on exception behavior.
        
        Args:
            execution_result: Execution result
            original_exception_type: Type of original exception
            
        Returns:
            1.0 if no exception occurs
            0.0 if same exception type occurs
            0.5 if different exception occurs
        """
        if execution_result.exception_type is None:
            # No exception - candidate fixed the issue
            return 1.0
        
        if execution_result.exception_type == original_exception_type:
            # Same exception - candidate didn't fix the issue
            return 0.0
        
        # Different exception - partial fix (may have introduced new issue)
        return 0.5
    
    def _score_code_similarity(self, original: str, candidate: str) -> float:
        """
        Score based on AST-level code similarity.
        
        Args:
            original: Original function code
            candidate: Candidate function code
            
        Returns:
            Similarity score from 0.0 to 1.0
        """
        try:
            similarity = compute_ast_similarity(original, candidate)
            return similarity
        except Exception as e:
            if self.debug:
                print(f"♣ Error computing similarity: {e}")
            # On error, return low similarity
            return 0.0
    
    def _score_complexity(self, original: str, candidate: str) -> float:
        """
        Score based on cyclomatic complexity change.
        
        Args:
            original: Original function code
            candidate: Candidate function code
            
        Returns:
            Score from 0.0 to 1.0
            1.0 if candidate complexity <= original
            Decreases proportionally for complexity increases
        """
        try:
            original_complexity = compute_cyclomatic_complexity(original)
            candidate_complexity = compute_cyclomatic_complexity(candidate)
            
            if candidate_complexity <= original_complexity:
                # Candidate is same or simpler - perfect score
                return 1.0
            
            # Candidate is more complex - apply penalty
            complexity_increase = candidate_complexity - original_complexity
            penalty = complexity_increase * self.complexity_penalty_rate
            
            # Score decreases with complexity increase
            score = max(0.0, 1.0 - penalty)
            
            return score
            
        except Exception as e:
            if self.debug:
                print(f"♣ Error computing complexity: {e}")
            # On error, return neutral score
            return 0.5
    
    def _calculate_combined_complexity_score(self, complexity_metrics) -> float:
        """
        Calculate combined complexity score from detailed metrics.
        
        Combines time, space, and cyclomatic complexity into a single normalized score.
        Lower complexity = higher score (normalized to [0.0, 1.0] range).
        
        Args:
            complexity_metrics: ComplexityMetrics object with detailed analysis
            
        Returns:
            Combined complexity score from 0.0 to 1.0
        """
        # Score time complexity (lower is better)
        time_score = self._score_big_o_complexity(complexity_metrics.time_complexity)
        
        # Score space complexity (lower is better)
        space_score = self._score_big_o_complexity(complexity_metrics.space_complexity)
        
        # Score cyclomatic complexity (lower is better)
        # Normalize cyclomatic complexity to [0.0, 1.0]
        # Use interpretation: Low (1.0), Medium (0.5), High (0.0)
        cyclomatic_interpretation = complexity_metrics.cyclomatic_interpretation
        if cyclomatic_interpretation == "Low":
            cyclomatic_score = 1.0
        elif cyclomatic_interpretation == "Medium":
            cyclomatic_score = 0.5
        else:  # High
            cyclomatic_score = 0.0
        
        # Apply comparison to original code
        comparison = complexity_metrics.comparison_to_original
        if comparison.get("improved", False):
            # Bonus for improved complexity
            improvement_bonus = 0.1
        else:
            improvement_bonus = 0.0
        
        # Calculate weighted combination
        combined_score = (
            time_score * self.complexity_weights['time_weight'] +
            space_score * self.complexity_weights['space_weight'] +
            cyclomatic_score * self.complexity_weights['cyclomatic_weight']
        )
        
        # Add improvement bonus
        combined_score = min(1.0, combined_score + improvement_bonus)
        
        return combined_score
    
    def _score_big_o_complexity(self, big_o: str) -> float:
        """
        Convert Big-O notation to normalized score.
        
        Args:
            big_o: Big-O notation string (e.g., "O(1)", "O(n)", "O(n²)")
            
        Returns:
            Score from 0.0 to 1.0 (lower complexity = higher score)
        """
        # Map Big-O to scores (lower complexity = higher score)
        complexity_scores = {
            "O(1)": 1.0,
            "O(log n)": 0.9,
            "O(n)": 0.7,
            "O(n log n)": 0.5,
            "O(n²)": 0.3,
            "O(n³)": 0.1,
            "O(2^n)": 0.05,
            "O(n!)": 0.0
        }
        
        # Handle O(n^k) patterns
        if big_o.startswith("O(n^"):
            try:
                exponent = int(big_o[4:-1])
                # Score decreases with exponent
                return max(0.0, 1.0 - (exponent * 0.2))
            except ValueError:
                pass
        
        # Return mapped score or default
        return complexity_scores.get(big_o, 0.5)
    
    def _calculate_weighted_total(
        self,
        test_score: float,
        exception_score: float,
        similarity_score: float,
        complexity_score: float
    ) -> float:
        """
        Calculate weighted total score.
        
        Args:
            test_score: Test passage score
            exception_score: Exception freedom score
            similarity_score: Code similarity score
            complexity_score: Complexity score
            
        Returns:
            Weighted total score from 0.0 to 1.0
        """
        # Calculate weighted sum
        weighted_sum = (
            test_score * self.weights['test_passage'] +
            exception_score * self.weights['exception_freedom'] +
            similarity_score * self.weights['code_similarity'] +
            complexity_score * self.weights['complexity']
        )
        
        # Normalize by sum of weights
        total_weight = sum(self.weights.values())
        
        if total_weight == 0:
            return 0.0
        
        total_score = weighted_sum / total_weight
        
        # Ensure score is in valid range
        return max(0.0, min(1.0, total_score))
