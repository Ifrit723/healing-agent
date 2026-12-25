"""
Semantic and Syntactic Analyzer
Validates code correctness using AST analysis.
"""

import ast
from typing import Dict, Any, List, Tuple


class SemanticAnalyzer:
    """
    Analyzes code for semantic and syntactic correctness.
    
    Checks:
    - Syntax validity (can be parsed)
    - Semantic correctness (valid Python constructs)
    - Variable usage (defined before use)
    - Function structure
    """
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize semantic analyzer with configuration."""
        self.config = config
        self.debug = config.get('DEBUG', False)
    
    def analyze(self, code: str, function_name: str) -> Dict[str, Any]:
        """
        Perform semantic and syntactic analysis on code.
        
        Args:
            code: Python code to analyze
            function_name: Name of the function being analyzed
            
        Returns:
            Dictionary with analysis results:
            - syntax_valid: bool
            - semantic_valid: bool
            - score: float (0.0 to 1.0)
            - issues: list of issues found
            - details: detailed analysis
        """
        result = {
            'syntax_valid': False,
            'semantic_valid': False,
            'score': 0.0,
            'issues': [],
            'details': {}
        }
        
        try:
            # Step 1: Syntax validation
            tree = ast.parse(code)
            result['syntax_valid'] = True
            
            # Step 2: Semantic validation
            semantic_issues = self._check_semantics(tree, function_name)
            result['issues'].extend(semantic_issues)
            
            if len(semantic_issues) == 0:
                result['semantic_valid'] = True
            
            # Step 3: Calculate score
            result['score'] = self._calculate_score(result)
            
            # Step 4: Detailed analysis
            result['details'] = self._analyze_structure(tree, function_name)
            
            if self.debug:
                print(f"♣ Semantic Analysis: syntax={result['syntax_valid']}, "
                      f"semantic={result['semantic_valid']}, score={result['score']:.3f}")
            
        except SyntaxError as e:
            result['syntax_valid'] = False
            result['issues'].append(f"Syntax error: {str(e)}")
            result['score'] = 0.0
            
            if self.debug:
                print(f"♣ Semantic Analysis: Syntax error - {str(e)}")
        
        except Exception as e:
            result['issues'].append(f"Analysis error: {str(e)}")
            if self.debug:
                print(f"♣ Semantic Analysis: Error - {str(e)}")
        
        return result
    
    def _check_semantics(self, tree: ast.AST, function_name: str) -> List[str]:
        """
        Check for semantic issues in the AST.
        
        Args:
            tree: AST tree
            function_name: Function name to analyze
            
        Returns:
            List of semantic issues found
        """
        issues = []
        
        # Find the target function
        function_node = None
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == function_name:
                function_node = node
                break
        
        if not function_node:
            issues.append(f"Function '{function_name}' not found in code")
            return issues
        
        # Check for undefined variables
        defined_vars = set(arg.arg for arg in function_node.args.args)
        
        for node in ast.walk(function_node):
            # Track assignments
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        defined_vars.add(target.id)
            
            # Check variable usage
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                if node.id not in defined_vars and not node.id in dir(__builtins__):
                    # Check if it's a builtin or imported
                    if not self._is_builtin_or_import(node.id, tree):
                        issues.append(f"Variable '{node.id}' may be used before definition")
        
        return issues
    
    def _is_builtin_or_import(self, name: str, tree: ast.AST) -> bool:
        """Check if a name is a builtin or imported."""
        # Check builtins
        if name in dir(__builtins__):
            return True
        
        # Check imports
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.asname == name or alias.name == name:
                        return True
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    if alias.asname == name or alias.name == name:
                        return True
        
        return False
    
    def _calculate_score(self, result: Dict[str, Any]) -> float:
        """
        Calculate semantic/syntactic score.
        
        Score breakdown:
        - Syntax valid: 0.5
        - Semantic valid: 0.5
        """
        score = 0.0
        
        if result['syntax_valid']:
            score += 0.5
        
        if result['semantic_valid']:
            score += 0.5
        
        return score
    
    def _analyze_structure(self, tree: ast.AST, function_name: str) -> Dict[str, Any]:
        """
        Analyze code structure for detailed information.
        
        Returns:
            Dictionary with structure details
        """
        details = {
            'num_functions': 0,
            'num_classes': 0,
            'num_imports': 0,
            'has_docstring': False,
            'num_statements': 0
        }
        
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                details['num_functions'] += 1
                if node.name == function_name:
                    # Check for docstring
                    if (ast.get_docstring(node) is not None):
                        details['has_docstring'] = True
                    # Count statements
                    details['num_statements'] = len(node.body)
            
            elif isinstance(node, ast.ClassDef):
                details['num_classes'] += 1
            
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                details['num_imports'] += 1
        
        return details
