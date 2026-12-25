"""
Tournament Selector - Selects best candidate through tournament-style comparison.

This module implements a single-elimination tournament to select the best
candidate patch based on scores and tie-breaking criteria.
"""

from typing import List, Tuple, Dict, Any
from .data_models import CandidatePatch, CandidateScore, TournamentMatch


class TournamentSelector:
    """
    Selects the best candidate using tournament-style comparison.
    
    Uses single-elimination bracket where candidates compete pairwise
    based on their total scores, with configurable tie-breaking.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the tournament selector.
        
        Args:
            config: Configuration dictionary with tie-breaker settings
        """
        self.config = config
        
        # Get tie-breaker criterion from config
        self.tie_breaker = config.get('MULTI_STRATEGY_CONFIG', {}).get(
            'tie_breaker', 'similarity'
        )
        
        self.debug = config.get('DEBUG', False)
    
    def select_best(
        self,
        candidates: List[CandidatePatch],
        scores: List[CandidateScore]
    ) -> Tuple[CandidatePatch, CandidateScore, List[TournamentMatch]]:
        """
        Select best candidate via tournament.
        
        Args:
            candidates: List of candidate patches
            scores: Corresponding scores (must be same length as candidates)
            
        Returns:
            Tuple of (winning_candidate, winning_score, match_history)
        """
        if len(candidates) == 0:
            raise ValueError("Cannot run tournament with no candidates")
        
        if len(candidates) != len(scores):
            raise ValueError("Candidates and scores must have same length")
        
        # Handle single candidate
        if len(candidates) == 1:
            if self.debug:
                print(f"♣ Tournament: Single candidate, automatic winner")
            return candidates[0], scores[0], []
        
        # Create initial bracket
        bracket = self._create_bracket(candidates, scores)
        match_history = []
        
        if self.debug:
            print(f"♣ Tournament: Starting with {len(bracket)} candidates")
        
        # Run tournament rounds until one candidate remains
        while len(bracket) > 1:
            next_bracket = []
            
            # Process pairs
            for i in range(0, len(bracket), 2):
                if i + 1 < len(bracket):
                    # We have a pair - run match
                    candidate_a, score_a = bracket[i]
                    candidate_b, score_b = bracket[i + 1]
                    
                    winner, winner_score, reason = self._compare_candidates(
                        candidate_a, score_a, candidate_b, score_b
                    )
                    
                    # Record match
                    match = TournamentMatch(
                        candidate_a=candidate_a,
                        candidate_b=candidate_b,
                        score_a=score_a,
                        score_b=score_b,
                        winner=winner,
                        reason=reason
                    )
                    match_history.append(match)
                    
                    next_bracket.append((winner, winner_score))
                    
                    if self.debug:
                        print(f"♣ Tournament match: {score_a.total_score:.3f} vs "
                              f"{score_b.total_score:.3f} -> Winner: {reason}")
                else:
                    # Odd number - this candidate gets a bye
                    next_bracket.append(bracket[i])
                    if self.debug:
                        print(f"♣ Tournament: Candidate gets bye to next round")
            
            bracket = next_bracket
        
        # Winner is the last remaining candidate
        winner, winner_score = bracket[0]
        
        if self.debug:
            print(f"♣ Tournament complete: Winner score = {winner_score.total_score:.3f}")
        
        return winner, winner_score, match_history
    
    def _create_bracket(
        self,
        candidates: List[CandidatePatch],
        scores: List[CandidateScore]
    ) -> List[Tuple[CandidatePatch, CandidateScore]]:
        """
        Create initial tournament bracket.
        
        Args:
            candidates: List of candidates
            scores: List of scores
            
        Returns:
            List of (candidate, score) tuples in bracket order
        """
        # Pair candidates with their scores
        bracket = list(zip(candidates, scores))
        
        # Sort by total score (descending) to seed the bracket
        # This ensures higher-scored candidates are more likely to advance
        bracket.sort(key=lambda x: x[1].total_score, reverse=True)
        
        return bracket
    
    def _compare_candidates(
        self,
        candidate_a: CandidatePatch,
        score_a: CandidateScore,
        candidate_b: CandidatePatch,
        score_b: CandidateScore
    ) -> Tuple[CandidatePatch, CandidateScore, str]:
        """
        Compare two candidates and return winner.
        
        Args:
            candidate_a: First candidate
            score_a: First candidate's score
            candidate_b: Second candidate
            score_b: Second candidate's score
            
        Returns:
            Tuple of (winner, winner_score, reason)
        """
        # Compare total scores
        if score_a.total_score > score_b.total_score:
            return candidate_a, score_a, f"Higher total score ({score_a.total_score:.3f} > {score_b.total_score:.3f})"
        elif score_b.total_score > score_a.total_score:
            return candidate_b, score_b, f"Higher total score ({score_b.total_score:.3f} > {score_a.total_score:.3f})"
        
        # Scores are tied - use tie-breaker
        return self._break_tie(candidate_a, score_a, candidate_b, score_b)
    
    def _break_tie(
        self,
        candidate_a: CandidatePatch,
        score_a: CandidateScore,
        candidate_b: CandidatePatch,
        score_b: CandidateScore
    ) -> Tuple[CandidatePatch, CandidateScore, str]:
        """
        Break tie using configured criterion.
        
        Args:
            candidate_a: First candidate
            score_a: First candidate's score
            candidate_b: Second candidate
            score_b: Second candidate's score
            
        Returns:
            Tuple of (winner, winner_score, reason)
        """
        # Use configured tie-breaker criterion
        if self.tie_breaker == 'similarity':
            if score_a.similarity_score > score_b.similarity_score:
                return candidate_a, score_a, f"Tie-breaker: similarity ({score_a.similarity_score:.3f} > {score_b.similarity_score:.3f})"
            elif score_b.similarity_score > score_a.similarity_score:
                return candidate_b, score_b, f"Tie-breaker: similarity ({score_b.similarity_score:.3f} > {score_a.similarity_score:.3f})"
        
        elif self.tie_breaker == 'complexity':
            if score_a.complexity_score > score_b.complexity_score:
                return candidate_a, score_a, f"Tie-breaker: complexity ({score_a.complexity_score:.3f} > {score_b.complexity_score:.3f})"
            elif score_b.complexity_score > score_a.complexity_score:
                return candidate_b, score_b, f"Tie-breaker: complexity ({score_b.complexity_score:.3f} > {score_a.complexity_score:.3f})"
        
        elif self.tie_breaker == 'test_passage':
            if score_a.test_score > score_b.test_score:
                return candidate_a, score_a, f"Tie-breaker: test passage ({score_a.test_score:.3f} > {score_b.test_score:.3f})"
            elif score_b.test_score > score_a.test_score:
                return candidate_b, score_b, f"Tie-breaker: test passage ({score_b.test_score:.3f} > {score_a.test_score:.3f})"
        
        elif self.tie_breaker == 'exception_freedom':
            if score_a.exception_score > score_b.exception_score:
                return candidate_a, score_a, f"Tie-breaker: exception freedom ({score_a.exception_score:.3f} > {score_b.exception_score:.3f})"
            elif score_b.exception_score > score_a.exception_score:
                return candidate_b, score_b, f"Tie-breaker: exception freedom ({score_b.exception_score:.3f} > {score_a.exception_score:.3f})"
        
        # Final tie-breaker: generation order (first candidate wins)
        return candidate_a, score_a, "Tie-breaker: generation order (first candidate)"
