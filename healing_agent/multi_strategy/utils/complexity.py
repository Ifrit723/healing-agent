"""
Cyclomatic complexity metrics for code analysis.

This module provides functions to compute cyclomatic complexity,
a quantitative measure of the number of linearly independent paths
through a program's source code.
"""

import ast
from typing import Set, Tuple


def count_decision_points(code: str) -> int:
    """
    Count decision points in code (if/while/for/and/or/except statements).
    
    Decision points are locations where the control flow can branch,
    contributing to cyclomatic complexity.
    
    Args:
        code: Python source code string
        
    Returns:
        Number of decision points found
        Returns 0 if code has syntax errors
    """
    try:
        tree = ast.parse(code)
        count = 0
        
        for node in ast.walk(tree):
            # Control flow statements
            if isinstance(node, (ast.If, ast.While, ast.For, ast.AsyncFor)):
                count += 1
            
            # Exception handling
            elif isinstance(node, ast.ExceptHandler):
                count += 1
            
            # Boolean operators (and/or create branches)
            elif isinstance(node, ast.BoolOp):
                # Each and/or adds a decision point
                count += len(node.values) - 1
            
            # Comprehensions (implicit loops)
            elif isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                # Each generator adds a decision point
                count += len(node.generators)
        
        return count
        
    except SyntaxError:
        return 0


def compute_cyclomatic_complexity(code: str) -> int:
    """
    Compute cyclomatic complexity using the formula: M = E - N + 2P
    
    Where:
        E = number of edges in the control flow graph
        N = number of nodes in the control flow graph
        P = number of connected components (usually 1 for a single function)
    
    For practical purposes, we use the simplified formula:
        M = decision_points + 1
    
    This is equivalent to counting the number of linearly independent paths.
    
    Args:
        code: Python source code string
        
    Returns:
        Cyclomatic complexity value (minimum 1)
        Returns 1 if code has syntax errors
    """
    try:
        tree = ast.parse(code)
        
        # Count decision points
        decision_points = 0
        
        for node in ast.walk(tree):
            # Control flow statements
            if isinstance(node, (ast.If, ast.While, ast.For, ast.AsyncFor)):
                decision_points += 1
            
            # Exception handling
            elif isinstance(node, ast.ExceptHandler):
                decision_points += 1
            
            # Boolean operators
            elif isinstance(node, ast.BoolOp):
                decision_points += len(node.values) - 1
            
            # Comprehensions
            elif isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                decision_points += len(node.generators)
            
            # Ternary expressions (conditional expressions)
            elif isinstance(node, ast.IfExp):
                decision_points += 1
        
        # Cyclomatic complexity = decision points + 1
        # (The +1 represents the single path through code with no branches)
        complexity = decision_points + 1
        
        return max(1, complexity)
        
    except SyntaxError:
        return 1


def compute_complexity_delta(original_code: str, candidate_code: str) -> int:
    """
    Compute the difference in cyclomatic complexity between two code snippets.
    
    Args:
        original_code: Original code
        candidate_code: Candidate (modified) code
        
    Returns:
        Complexity delta (candidate - original)
        Positive values mean candidate is more complex
        Negative values mean candidate is simpler
    """
    original_complexity = compute_cyclomatic_complexity(original_code)
    candidate_complexity = compute_cyclomatic_complexity(candidate_code)
    
    return candidate_complexity - original_complexity
