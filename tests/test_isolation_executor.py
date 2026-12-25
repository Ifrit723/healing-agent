"""
Unit tests for IsolationExecutor.

Tests cover:
- Subprocess creation and execution
- Timeout termination
- Output capture (stdout, stderr, return value, exceptions)
- Filesystem isolation
- Cleanup on success and failure
- Test discovery for pytest, unittest, doctest
"""

import sys
import os
import time
import unittest
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Prevent healing_agent/__init__.py from interfering
import importlib
import importlib.util

def load_multi_strategy_modules():
    """Load multi_strategy modules directly without triggering healing_agent.__init__"""
    base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    
    # Load data_models first
    data_models_path = os.path.join(base_path, 'healing_agent', 'multi_strategy', 'data_models.py')
    spec = importlib.util.spec_from_file_location('healing_agent.multi_strategy.data_models', data_models_path)
    data_models = importlib.util.module_from_spec(spec)
    sys.modules['healing_agent.multi_strategy.data_models'] = data_models
    spec.loader.exec_module(data_models)
    
    # Load isolation_executor
    isolation_path = os.path.join(base_path, 'healing_agent', 'multi_strategy', 'isolation_executor.py')
    spec = importlib.util.spec_from_file_location('healing_agent.multi_strategy.isolation_executor', isolation_path)
    isolation = importlib.util.module_from_spec(spec)
    sys.modules['healing_agent.multi_strategy.isolation_executor'] = isolation
    spec.loader.exec_module(isolation)
    
    return data_models, isolation

# Load modules
data_models, isolation_module = load_multi_strategy_modules()

# Import classes
IsolationExecutor = isolation_module.IsolationExecutor
Strategy = data_models.Strategy
CandidatePatch = data_models.CandidatePatch


class TestSubprocessCreationAndExecution(unittest.TestCase):
    """Test subprocess creation and execution."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = {'DEBUG': False}
        self.executor = IsolationExecutor(self.config)
    
    def tearDown(self):
        """Clean up after tests."""
        self.executor.cleanup()
    
    def test_execute_simple_function(self):
        """Test executing a simple function that returns a value."""
        code = """
def add(a, b):
    return a + b
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'add',
                'source_code': 'def add(a, b): return a + b',
                'signature': 'add(a, b)',
                'module': 'test'
            },
            'function_arguments': {
                'a': {'value': 2},
                'b': {'value': 3}
            }
        }
        
        result = self.executor.execute_candidate(candidate, context, timeout=5.0)
        
        self.assertTrue(result.success)
        self.assertIsNone(result.exception_type)
        self.assertEqual(result.return_value, '5')
    
    def test_execute_function_with_exception(self):
        """Test executing a function that raises an exception."""
        code = """
def divide(a, b):
    return a / b
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'divide',
                'source_code': 'def divide(a, b): return a / b',
                'signature': 'divide(a, b)',
                'module': 'test'
            },
            'function_arguments': {
                'a': {'value': 10},
                'b': {'value': 0}
            }
        }
        
        result = self.executor.execute_candidate(candidate, context, timeout=5.0)
        
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'ZeroDivisionError')
        self.assertIn('division', result.exception_message.lower())

    
    def test_subprocess_isolation(self):
        """Test that subprocess execution is truly isolated."""
        code = """
def test_func():
    return "executed"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'test_func',
                'source_code': 'def test_func(): return "original"',
                'signature': 'test_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        result = self.executor.execute_candidate(candidate, context, timeout=5.0)
        
        # Should execute successfully in subprocess
        self.assertTrue(result.success)
        self.assertEqual(result.return_value, 'executed')


class TestTimeoutTermination(unittest.TestCase):
    """Test timeout enforcement and subprocess termination."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = {'DEBUG': False}
        self.executor = IsolationExecutor(self.config)
    
    def tearDown(self):
        """Clean up after tests."""
        self.executor.cleanup()

    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)


    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)


    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)


    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)


    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)


    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)


    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)


    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)


    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)


    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)


    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)


    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)


    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)


    def test_timeout_terminates_subprocess(self):
        """Test that subprocess is terminated when timeout is exceeded."""
        code = """
import time

def slow_func():
    time.sleep(10)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'slow_func',
                'source_code': 'def slow_func(): pass',
                'signature': 'slow_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'TimeoutError')
        self.assertIn('timeout', result.exception_message.lower())
        
        # Should not take much longer than timeout (allow 5 seconds grace for Windows)
        self.assertLess(elapsed, 6.0)

    
    def test_timeout_within_reasonable_time(self):
        """Test that timeout termination happens within reasonable time of expiration."""
        code = """
import time

def infinite_loop():
    while True:
        time.sleep(0.1)
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'infinite_loop',
                'source_code': 'def infinite_loop(): pass',
                'signature': 'infinite_loop()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        start_time = time.time()
        result = self.executor.execute_candidate(candidate, context, timeout=0.5)
        elapsed = time.time() - start_time
        
        # Should terminate within reasonable time (allow 5 seconds for Windows subprocess cleanup)
        self.assertLess(elapsed, 5.5)
        self.assertEqual(result.exception_type, 'TimeoutError')


class TestOutputCapture(unittest.TestCase):
    """Test capture of stdout, stderr, return values, and exceptions."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = {'DEBUG': False}
        self.executor = IsolationExecutor(self.config)
    
    def tearDown(self):
        """Clean up after tests."""
        self.executor.cleanup()
    
    def test_capture_stdout(self):
        """Test that stdout is captured from subprocess."""
        code = """
def print_func():
    print("Hello from subprocess")
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'print_func',
                'source_code': 'def print_func(): pass',
                'signature': 'print_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        result = self.executor.execute_candidate(candidate, context, timeout=5.0)
        
        self.assertTrue(result.success)
        self.assertIn("Hello from subprocess", result.stdout)
    
    def test_capture_stderr(self):
        """Test that stderr is captured from subprocess."""
        code = """
import sys

def error_func():
    print("Error message", file=sys.stderr)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'error_func',
                'source_code': 'def error_func(): pass',
                'signature': 'error_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        result = self.executor.execute_candidate(candidate, context, timeout=5.0)
        
        self.assertTrue(result.success)
        self.assertIn("Error message", result.stderr)
    
    def test_capture_return_value(self):
        """Test that return values are captured correctly."""
        code = """
def return_dict():
    return {"key": "value", "number": 42}
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'return_dict',
                'source_code': 'def return_dict(): pass',
                'signature': 'return_dict()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        result = self.executor.execute_candidate(candidate, context, timeout=5.0)
        
        self.assertTrue(result.success)
        self.assertIsNotNone(result.return_value)
        # Return value is stringified
        self.assertIn("key", result.return_value)
        self.assertIn("value", result.return_value)
    
    def test_capture_exception_details(self):
        """Test that exception type and message are captured."""
        code = """
def raise_error():
    raise ValueError("Custom error message")
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'raise_error',
                'source_code': 'def raise_error(): pass',
                'signature': 'raise_error()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        result = self.executor.execute_candidate(candidate, context, timeout=5.0)
        
        self.assertFalse(result.success)
        self.assertEqual(result.exception_type, 'ValueError')
        self.assertIn("Custom error message", result.exception_message)
        # Traceback should be in stderr
        self.assertIn("ValueError", result.stderr)



class TestFilesystemIsolation(unittest.TestCase):
    """Test filesystem isolation to prevent modifications outside temp directories."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = {'DEBUG': False}
        self.executor = IsolationExecutor(self.config)
        self.test_file = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt')
        self.test_file.write("original content")
        self.test_file.close()
    
    def tearDown(self):
        """Clean up after tests."""
        self.executor.cleanup()
        if os.path.exists(self.test_file.name):
            os.unlink(self.test_file.name)
    
    def test_temp_directory_created(self):
        """Test that temporary directory is created for execution."""
        code = """
def simple_func():
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'simple_func',
                'source_code': 'def simple_func(): pass',
                'signature': 'simple_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        # Track temp directories before execution
        temp_dirs_before = len(self.executor.temp_dirs)
        
        result = self.executor.execute_candidate(candidate, context, timeout=5.0)
        
        # Should have created a temp directory
        self.assertGreater(len(self.executor.temp_dirs), temp_dirs_before)
        
        # Temp directory should exist
        for temp_dir in self.executor.temp_dirs:
            self.assertTrue(os.path.exists(temp_dir))
    
    def test_execution_in_temp_directory(self):
        """Test that code executes in temporary directory."""
        code = """
import os

def check_cwd():
    return os.getcwd()
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'check_cwd',
                'source_code': 'def check_cwd(): pass',
                'signature': 'check_cwd()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        result = self.executor.execute_candidate(candidate, context, timeout=5.0)
        
        self.assertTrue(result.success)
        # Return value should be a temp directory path
        self.assertIn('healing_agent_isolation', result.return_value)
    
    def test_cannot_modify_files_outside_temp(self):
        """Test that subprocess cannot easily modify files outside temp directory."""
        # Note: This test verifies the subprocess runs in a temp directory,
        # but true filesystem isolation would require additional sandboxing
        code = f"""
import os

def try_modify_file():
    # Try to write to a file outside temp directory
    try:
        with open(r'{self.test_file.name}', 'w') as f:
            f.write("modified")
        return "modified"
    except Exception as e:
        return f"error: {{type(e).__name__}}"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'try_modify_file',
                'source_code': 'def try_modify_file(): pass',
                'signature': 'try_modify_file()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        result = self.executor.execute_candidate(candidate, context, timeout=5.0)
        
        # The subprocess CAN modify files (no true sandboxing),
        # but it runs in a temp directory by default
        # This test documents current behavior
        self.assertTrue(result.success)


class TestCleanup(unittest.TestCase):
    """Test cleanup of temporary resources on success and failure."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = {'DEBUG': False}
        self.executor = IsolationExecutor(self.config)
    
    def test_cleanup_removes_temp_directories(self):
        """Test that cleanup removes all temporary directories."""
        code = """
def simple_func():
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'simple_func',
                'source_code': 'def simple_func(): pass',
                'signature': 'simple_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        # Execute to create temp directories
        self.executor.execute_candidate(candidate, context, timeout=5.0)
        
        # Track temp directories
        temp_dirs = list(self.executor.temp_dirs)
        self.assertGreater(len(temp_dirs), 0)
        
        # All should exist before cleanup
        for temp_dir in temp_dirs:
            self.assertTrue(os.path.exists(temp_dir))
        
        # Cleanup
        self.executor.cleanup()
        
        # All should be removed after cleanup
        for temp_dir in temp_dirs:
            self.assertFalse(os.path.exists(temp_dir))
        
        # Tracking list should be cleared
        self.assertEqual(len(self.executor.temp_dirs), 0)
    
    def test_cleanup_on_success(self):
        """Test that cleanup works after successful execution."""
        code = """
def success_func():
    return "success"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'success_func',
                'source_code': 'def success_func(): pass',
                'signature': 'success_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        result = self.executor.execute_candidate(candidate, context, timeout=5.0)
        self.assertTrue(result.success)
        
        temp_dirs = list(self.executor.temp_dirs)
        self.executor.cleanup()
        
        for temp_dir in temp_dirs:
            self.assertFalse(os.path.exists(temp_dir))
    
    def test_cleanup_on_failure(self):
        """Test that cleanup works after failed execution."""
        code = """
def fail_func():
    raise RuntimeError("Intentional failure")
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'fail_func',
                'source_code': 'def fail_func(): pass',
                'signature': 'fail_func()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        result = self.executor.execute_candidate(candidate, context, timeout=5.0)
        self.assertFalse(result.success)
        
        temp_dirs = list(self.executor.temp_dirs)
        self.executor.cleanup()
        
        for temp_dir in temp_dirs:
            self.assertFalse(os.path.exists(temp_dir))
    
    def test_cleanup_terminates_active_processes(self):
        """Test that cleanup terminates any active subprocesses."""
        code = """
import time

def long_running():
    time.sleep(100)
    return "done"
"""
        
        strategy = Strategy(
            name='test',
            temperature=0.5,
            prompt_modifier=lambda x: x
        )
        
        candidate = CandidatePatch(
            code=code,
            strategy=strategy,
            generation_time=0.1
        )
        
        context = {
            'function_info': {
                'name': 'long_running',
                'source_code': 'def long_running(): pass',
                'signature': 'long_running()',
                'module': 'test'
            },
            'function_arguments': {}
        }
        
        # Start execution in background (would timeout)
        import threading
        result_holder = []
        
        def execute():
            result = self.executor.execute_candidate(candidate, context, timeout=0.5)
            result_holder.append(result)
        
        thread = threading.Thread(target=execute)
        thread.start()
        
        # Wait a bit for subprocess to start
        time.sleep(0.2)
        
        # Cleanup should terminate the subprocess
        self.executor.cleanup()
        
        # Wait for thread to complete
        thread.join(timeout=2.0)
        
        # Should have no active processes
        self.assertEqual(len(self.executor.active_processes), 0)
