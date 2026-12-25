"""
Test discovery and execution utilities.

This module provides standalone functions for discovering and running tests.
Note: The main test execution is handled by IsolationExecutor, but these
utilities can be used independently for testing or analysis purposes.
"""

import subprocess
import sys
import os
from typing import List, Optional, Tuple
from pathlib import Path


def discover_tests(function_name: str, module_path: str) -> List[str]:
    """
    Discover tests for a function across pytest, unittest, and doctest.
    
    Args:
        function_name: Name of the function to find tests for
        module_path: Path to the module file
        
    Returns:
        List of test identifiers that can be passed to run_tests()
    """
    test_ids = []
    
    if not os.path.exists(module_path):
        return test_ids
    
    module_dir = os.path.dirname(module_path)
    module_name = os.path.basename(module_path).replace('.py', '')
    
    # Discover pytest tests
    try:
        # Look for test files in the same directory
        test_file_patterns = [
            f'test_{module_name}.py',
            f'{module_name}_test.py',
            f'test_{function_name}.py',
        ]
        
        for pattern in test_file_patterns:
            test_file = os.path.join(module_dir, pattern)
            if os.path.exists(test_file):
                # Add pytest test file
                test_ids.append(f'pytest::{test_file}')
    except Exception:
        pass
    
    # Discover unittest tests
    try:
        # Look for unittest test classes
        test_class_name = f'Test{function_name.capitalize()}'
        test_file = os.path.join(module_dir, f'test_{module_name}.py')
        if os.path.exists(test_file):
            test_ids.append(f'unittest::{test_file}::{test_class_name}')
    except Exception:
        pass
    
    # Discover doctests
    try:
        # Doctests are in the module itself
        if os.path.exists(module_path):
            test_ids.append(f'doctest::{module_path}')
    except Exception:
        pass
    
    return test_ids


def run_tests(test_ids: List[str], timeout: float = 30.0) -> Tuple[int, int, int, List[str]]:
    """
    Run tests and capture results.
    
    Args:
        test_ids: List of test identifiers from discover_tests()
        timeout: Maximum time for all tests (seconds)
        
    Returns:
        Tuple of (total_tests, passed_tests, failed_tests, error_messages)
    """
    total = 0
    passed = 0
    failed = 0
    errors = []
    
    for test_id in test_ids:
        try:
            if test_id.startswith('pytest::'):
                # Run pytest
                test_file = test_id.replace('pytest::', '')
                result = subprocess.run(
                    [sys.executable, '-m', 'pytest', test_file, '-v', '--tb=short'],
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=os.path.dirname(test_file) or '.'
                )
                
                # Parse pytest output
                output = result.stdout + result.stderr
                if 'passed' in output:
                    # Extract test counts from pytest output
                    import re
                    match = re.search(r'(\d+) passed', output)
                    if match:
                        count = int(match.group(1))
                        total += count
                        passed += count
                
                if 'failed' in output:
                    match = re.search(r'(\d+) failed', output)
                    if match:
                        count = int(match.group(1))
                        total += count
                        failed += count
                        errors.append(f'pytest failures in {test_file}')
                
            elif test_id.startswith('unittest::'):
                # Run unittest
                parts = test_id.replace('unittest::', '').split('::')
                test_file = parts[0]
                test_class = parts[1] if len(parts) > 1 else None
                
                cmd = [sys.executable, '-m', 'unittest']
                if test_class:
                    # Convert file path to module path
                    module = test_file.replace('.py', '').replace(os.sep, '.')
                    cmd.append(f'{module}.{test_class}')
                else:
                    cmd.append(test_file)
                
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=os.path.dirname(test_file) or '.'
                )
                
                # Parse unittest output
                output = result.stdout + result.stderr
                if 'OK' in output or 'Ran' in output:
                    import re
                    match = re.search(r'Ran (\d+) test', output)
                    if match:
                        count = int(match.group(1))
                        total += count
                        if result.returncode == 0:
                            passed += count
                        else:
                            failed += count
                            errors.append(f'unittest failures in {test_file}')
                
            elif test_id.startswith('doctest::'):
                # Run doctest
                test_file = test_id.replace('doctest::', '')
                result = subprocess.run(
                    [sys.executable, '-m', 'doctest', test_file, '-v'],
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=os.path.dirname(test_file) or '.'
                )
                
                # Parse doctest output
                output = result.stdout + result.stderr
                if 'passed' in output or 'items passed' in output:
                    import re
                    match = re.search(r'(\d+) items passed', output)
                    if match:
                        count = int(match.group(1))
                        total += count
                        passed += count
                
                if 'failed' in output or 'items had failures' in output:
                    match = re.search(r'(\d+) items had failures', output)
                    if match:
                        count = int(match.group(1))
                        total += count
                        failed += count
                        errors.append(f'doctest failures in {test_file}')
                        
        except subprocess.TimeoutExpired:
            errors.append(f'Test timeout: {test_id}')
            failed += 1
            total += 1
        except Exception as e:
            errors.append(f'Test error in {test_id}: {str(e)}')
    
    return total, passed, failed, errors
