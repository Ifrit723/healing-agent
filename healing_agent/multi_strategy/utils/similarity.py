"""
Code similarity metrics using AST-based comparison.

This module provides functions to compute similarity between code snippets
by comparing their Abstract Syntax Tree (AST) structures, ignoring superficial
differences like whitespace, comments, and docstrings.
"""

import ast
import re
from typing import List


def normalize_code(code: str) -> str:
    """
    Normalize code by removing comments, docstrings, and extra whitespace.
    
    Args:
        code: Python source code string
        
    Returns:
        Normalized code string with comments and docstrings removed
    """
    try:
        # Parse the code to AST
        tree = ast.parse(code)
        
        # Remove docstrings by visiting all nodes
        for node in ast.walk(tree):
            # Remove module docstrings
            if isinstance(node, ast.Module) and node.body:
                if isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, (ast.Str, ast.Constant)):
                    node.body.pop(0)
            
            # Remove function/class docstrings
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if node.body and isinstance(node.body[0], ast.Expr):
                    if isinstance(node.body[0].value, (ast.Str, ast.Constant)):
                        node.body.pop(0)
        
        # Convert back to code (this removes comments automatically)
        normalized = ast.unparse(tree)
        
        # Remove extra whitespace
        normalized = re.sub(r'\s+', ' ', normalized)
        normalized = normalized.strip()
        
        return normalized
    except SyntaxError:
        # If code has syntax errors, return original with whitespace normalized
        return re.sub(r'\s+', ' ', code).strip()


def ast_to_sequence(tree: ast.AST) -> List[str]:
    """
    Convert an AST to a sequence of node type names.
    
    This creates a linearized representation of the AST structure
    that can be used for sequence comparison algorithms.
    
    Args:
        tree: AST tree or node
        
    Returns:
        List of node type names in depth-first order
    """
    sequence = []
    
    for node in ast.walk(tree):
        # Use the node class name as the type
        node_type = node.__class__.__name__
        sequence.append(node_type)
    
    return sequence


def compute_ast_similarity(code_a: str, code_b: str) -> float:
    """
    Compute similarity between two code snippets using AST comparison.
    
    Uses normalized Levenshtein distance on AST node sequences to measure
    structural similarity while ignoring superficial differences.
    
    Args:
        code_a: First code snippet
        code_b: Second code snippet
        
    Returns:
        Similarity score from 0.0 (completely different) to 1.0 (identical)
        Returns 1.0 if both codes are AST-equivalent
        Returns 0.0 if either code has syntax errors
    """
    try:
        # Parse both code snippets
        tree_a = ast.parse(code_a)
        tree_b = ast.parse(code_b)
        
        # Check if they're AST-equivalent by comparing unparsed versions
        try:
            normalized_a = ast.unparse(tree_a)
            normalized_b = ast.unparse(tree_b)
            
            # Remove all whitespace for comparison
            normalized_a = re.sub(r'\s+', '', normalized_a)
            normalized_b = re.sub(r'\s+', '', normalized_b)
            
            if normalized_a == normalized_b:
                return 1.0
        except:
            pass
        
        # Convert to sequences
        seq_a = ast_to_sequence(tree_a)
        seq_b = ast_to_sequence(tree_b)
        
        # Compute Levenshtein distance
        distance = _levenshtein_distance(seq_a, seq_b)
        
        # Normalize by the length of the longer sequence
        max_len = max(len(seq_a), len(seq_b))
        if max_len == 0:
            return 1.0
        
        # Convert distance to similarity (0 distance = 1.0 similarity)
        similarity = 1.0 - (distance / max_len)
        
        return max(0.0, min(1.0, similarity))
        
    except SyntaxError:
        # If either code has syntax errors, return 0.0
        return 0.0


def _levenshtein_distance(seq_a: List[str], seq_b: List[str]) -> int:
    """
    Compute Levenshtein distance between two sequences.
    
    Uses dynamic programming to efficiently compute the minimum number
    of edits (insertions, deletions, substitutions) needed to transform
    one sequence into another.
    
    Args:
        seq_a: First sequence
        seq_b: Second sequence
        
    Returns:
        Levenshtein distance (number of edits)
    """
    len_a = len(seq_a)
    len_b = len(seq_b)
    
    # Create distance matrix
    dp = [[0] * (len_b + 1) for _ in range(len_a + 1)]
    
    # Initialize base cases
    for i in range(len_a + 1):
        dp[i][0] = i
    for j in range(len_b + 1):
        dp[0][j] = j
    
    # Fill the matrix
    for i in range(1, len_a + 1):
        for j in range(1, len_b + 1):
            if seq_a[i - 1] == seq_b[j - 1]:
                # No edit needed
                dp[i][j] = dp[i - 1][j - 1]
            else:
                # Take minimum of insert, delete, or substitute
                dp[i][j] = 1 + min(
                    dp[i - 1][j],      # Delete from seq_a
                    dp[i][j - 1],      # Insert into seq_a
                    dp[i - 1][j - 1]   # Substitute
                )
    
    return dp[len_a][len_b]
