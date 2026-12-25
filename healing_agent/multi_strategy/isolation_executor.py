"""
Isolation Executor - Executes candidate patches in isolated subprocesses.
"""

import os
import sys
import tempfile
import shutil
import subprocess
import time
import json
from typing import Dict, Any, Optional, List
from pathlib import Path

from .data_models import CandidatePatch, ExecutionResult, TestResults


class IsolationExecutor:
    """
    Executes candidate patches in isolated subprocesses.
    
    This class provides process isolation to prevent failing candidates from
    crashing the main application or affecting other candidates.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the isolation executor.
        
        Args:
            config: Configuration dictionary from healing_agent_config.py
        """
        self.config = config
        self.debug = config.get('DEBUG', False)
        self.temp_dirs = []  # Track temp directories for cleanup
        self.active_processes = []  # Track active subprocesses
        
    def execute_candidate(
        self,
        candidate: CandidatePatch,
        original_context: Dict[str, Any],
        timeout: float
    ) -> ExecutionResult:
        """
        Execute candidate in isolated subprocess.
        
        Args:
            candidate: The candidate patch to execute
            original_context: Original exception context with inputs
            timeout: Maximum execution time (seconds)
            
        Returns:
            Execution result with all captured data
        """
        start_time = time.time()
        
        try:
            # Create temporary environment
            temp_dir = self._create_temp_environment()
            
            # Execute in subprocess
            result = self._execute_in_subprocess(
                candidate.code,
                original_context,
                temp_dir,
                timeout
            )
            
            # Discover and run tests if available
            function_name = original_context.get('function_info', {}).get('name')
            if function_name:
                test_results = self._discover_and_run_tests(
                    function_name,
                    temp_dir,
                    timeout
                )
                result.test_results = test_results
            
            result.execution_time = time.time() - start_time
            return result
            
        except Exception as e:
            if self.debug:
                print(f"♣ Error executing candidate: {str(e)}")
                import traceback
                traceback.print_exc()
            
            return ExecutionResult(
                success=False,
                exception_type=type(e).__name__,
                exception_message=str(e),
                execution_time=time.time() - start_time
            )
    
    def _create_temp_environment(self) -> str:
        """
        Create temporary directory for subprocess.
        
        Returns:
            Path to temporary directory
        """
        temp_dir = tempfile.mkdtemp(prefix='healing_agent_isolation_')
        self.temp_dirs.append(temp_dir)
        
        if self.debug:
            print(f"♣ Created temp environment: {temp_dir}")
        
        return temp_dir
    
    def _execute_in_subprocess(
        self,
        code: str,
        original_context: Dict[str, Any],
        temp_dir: str,
        timeout: float
    ) -> ExecutionResult:
        """
        Execute code in subprocess with timeout.
        
        Args:
            code: The candidate code to execute
            original_context: Original exception context
            temp_dir: Temporary directory for execution
            timeout: Maximum execution time (seconds)
            
        Returns:
            Execution result
        """
        # Extract function info and arguments
        function_info = original_context.get('function_info', {})
        function_args = original_context.get('function_arguments', {})
        function_name = function_info.get('name', 'unknown_function')
        
        # Prepare execution script
        execution_script = self._prepare_execution_script(
            code,
            function_name,
            function_args
        )
        
        # Write script to temp directory
        script_path = os.path.join(temp_dir, 'execute_candidate.py')
        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(execution_script)
        
        # Execute in subprocess
        try:
            start_time = time.time()
            
            process = subprocess.Popen(
                [sys.executable, script_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=temp_dir,
                text=True
            )
            
            self.active_processes.append(process)
            
            try:
                stdout, stderr = process.communicate(timeout=timeout)
                execution_time = time.time() - start_time
                
                # Parse result from stdout
                result = self._parse_execution_output(stdout, stderr, process.returncode)
                result.execution_time = execution_time
                
                return result
                
            except subprocess.TimeoutExpired:
                # Terminate process on timeout
                process.kill()
                process.wait()
                
                if self.debug:
                    print(f"♣ Subprocess execution timed out after {timeout}s")
                
                return ExecutionResult(
                    success=False,
                    exception_type='TimeoutError',
                    exception_message=f'Execution exceeded {timeout}s timeout',
                    execution_time=timeout
                )
            finally:
                if process in self.active_processes:
                    self.active_processes.remove(process)
                
        except Exception as e:
            if self.debug:
                print(f"♣ Subprocess execution error: {str(e)}")
            
            return ExecutionResult(
                success=False,
                exception_type=type(e).__name__,
                exception_message=str(e),
                execution_time=time.time() - start_time
            )
    
    def _prepare_execution_script(
        self,
        code: str,
        function_name: str,
        function_args: Dict[str, Any]
    ) -> str:
        """
        Prepare Python script for subprocess execution.
        
        Args:
            code: The candidate code
            function_name: Name of the function to execute
            function_args: Arguments to pass to the function
            
        Returns:
            Complete Python script as string
        """
        # Prepare arguments
        args_dict = {}
        for arg_name, arg_data in function_args.items():
            args_dict[arg_name] = arg_data.get('value')
        
        # Serialize arguments
        args_json = json.dumps(args_dict, default=str)
        
        script = f"""
import json
import sys
import traceback

# Candidate code
{code}

# Execute function with original arguments
if __name__ == '__main__':
    try:
        args = json.loads('''{args_json}''')
        result = {function_name}(**args)
        
        # Output result as JSON
        output = {{
            'success': True,
            'return_value': str(result),
            'exception_type': None,
            'exception_message': None
        }}
        print('__RESULT_START__')
        print(json.dumps(output))
        print('__RESULT_END__')
        
    except Exception as e:
        # Output exception as JSON
        output = {{
            'success': False,
            'return_value': None,
            'exception_type': type(e).__name__,
            'exception_message': str(e)
        }}
        print('__RESULT_START__')
        print(json.dumps(output))
        print('__RESULT_END__')
        
        # Also print traceback to stderr
        traceback.print_exc(file=sys.stderr)
"""
        return script
    
    def _parse_execution_output(
        self,
        stdout: str,
        stderr: str,
        returncode: int
    ) -> ExecutionResult:
        """
        Parse execution output from subprocess.
        
        Args:
            stdout: Standard output from subprocess
            stderr: Standard error from subprocess
            returncode: Process return code
            
        Returns:
            ExecutionResult
        """
        # Try to extract JSON result
        try:
            # Find result between markers
            start_marker = '__RESULT_START__'
            end_marker = '__RESULT_END__'
            
            if start_marker in stdout and end_marker in stdout:
                start_idx = stdout.index(start_marker) + len(start_marker)
                end_idx = stdout.index(end_marker)
                result_json = stdout[start_idx:end_idx].strip()
                
                result_data = json.loads(result_json)
                
                return ExecutionResult(
                    success=result_data.get('success', False),
                    exception_type=result_data.get('exception_type'),
                    exception_message=result_data.get('exception_message'),
                    return_value=result_data.get('return_value'),
                    stdout=stdout,
                    stderr=stderr
                )
            else:
                # No result markers found
                return ExecutionResult(
                    success=False,
                    exception_type='ExecutionError',
                    exception_message='Failed to parse execution result',
                    stdout=stdout,
                    stderr=stderr
                )
                
        except Exception as e:
            if self.debug:
                print(f"♣ Error parsing execution output: {str(e)}")
            
            return ExecutionResult(
                success=False,
                exception_type='ParseError',
                exception_message=f'Failed to parse execution output: {str(e)}',
                stdout=stdout,
                stderr=stderr
            )
    
    def _discover_and_run_tests(
        self,
        function_name: str,
        temp_dir: str,
        timeout: float
    ) -> Optional[TestResults]:
        """
        Discover and execute tests for the function.
        
        Supports pytest, unittest, and doctest formats.
        
        Args:
            function_name: Name of the function being tested
            temp_dir: Temporary directory containing the code
            timeout: Maximum test execution time (seconds)
            
        Returns:
            TestResults or None if no tests found
        """
        # Look for test files in the project
        test_patterns = [
            f'test_{function_name}.py',
            f'test_*{function_name}*.py',
            f'*_test.py'
        ]
        
        # Search for test files in common locations
        test_dirs = ['tests', 'test', '.']
        test_files = []
        
        for test_dir in test_dirs:
            test_path = Path(test_dir)
            if test_path.exists() and test_path.is_dir():
                for pattern in test_patterns:
                    test_files.extend(test_path.glob(pattern))
        
        if not test_files:
            if self.debug:
                print(f"♣ No tests found for {function_name}")
            return None
        
        if self.debug:
            print(f"♣ Found {len(test_files)} test file(s) for {function_name}")
        
        # Try pytest first
        try:
            test_file_paths = [str(f) for f in test_files]
            result = self._run_pytest(test_file_paths, timeout)
            if result:
                return result
        except Exception as e:
            if self.debug:
                print(f"♣ Pytest execution failed: {str(e)}")
        
        # Fallback to unittest
        try:
            result = self._run_unittest(test_files, timeout)
            if result:
                return result
        except Exception as e:
            if self.debug:
                print(f"♣ Unittest execution failed: {str(e)}")
        
        return None
    
    def _run_pytest(self, test_files: List[str], timeout: float) -> Optional[TestResults]:
        """
        Run tests using pytest.
        
        Args:
            test_files: List of test file paths
            timeout: Maximum execution time (seconds)
            
        Returns:
            TestResults or None if pytest not available
        """
        try:
            # Check if pytest is available
            subprocess.run(
                [sys.executable, '-m', 'pytest', '--version'],
                capture_output=True,
                timeout=5
            )
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError, FileNotFoundError):
            return None
        
        try:
            # Run pytest with JSON report
            cmd = [
                sys.executable, '-m', 'pytest',
                '--tb=short',
                '-v',
                '--quiet'
            ] + test_files
            
            process = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            # Parse pytest output
            return self._parse_pytest_output(process.stdout, process.stderr)
            
        except subprocess.TimeoutExpired:
            if self.debug:
                print(f"♣ Pytest execution timed out after {timeout}s")
            return None
        except Exception as e:
            if self.debug:
                print(f"♣ Error running pytest: {str(e)}")
            return None
    
    def _run_unittest(self, test_files: List[Path], timeout: float) -> Optional[TestResults]:
        """
        Run tests using unittest.
        
        Args:
            test_files: List of test file paths
            timeout: Maximum execution time (seconds)
            
        Returns:
            TestResults or None if execution fails
        """
        try:
            # Run unittest discover
            cmd = [
                sys.executable, '-m', 'unittest',
                'discover',
                '-s', '.',
                '-p', 'test_*.py',
                '-v'
            ]
            
            process = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            # Parse unittest output
            return self._parse_unittest_output(process.stdout, process.stderr)
            
        except subprocess.TimeoutExpired:
            if self.debug:
                print(f"♣ Unittest execution timed out after {timeout}s")
            return None
        except Exception as e:
            if self.debug:
                print(f"♣ Error running unittest: {str(e)}")
            return None
    
    def _parse_pytest_output(self, stdout: str, stderr: str) -> Optional[TestResults]:
        """
        Parse pytest output to extract test results.
        
        Args:
            stdout: Standard output from pytest
            stderr: Standard error from pytest
            
        Returns:
            TestResults or None if parsing fails
        """
        try:
            # Look for pytest summary line (e.g., "5 passed, 2 failed in 1.23s")
            import re
            
            passed = 0
            failed = 0
            errors = []
            
            # Parse passed tests
            passed_match = re.search(r'(\d+) passed', stdout)
            if passed_match:
                passed = int(passed_match.group(1))
            
            # Parse failed tests
            failed_match = re.search(r'(\d+) failed', stdout)
            if failed_match:
                failed = int(failed_match.group(1))
            
            # Extract error messages
            error_lines = [line for line in stdout.split('\n') if 'FAILED' in line or 'ERROR' in line]
            errors = error_lines[:10]  # Limit to first 10 errors
            
            total = passed + failed
            
            if total > 0:
                return TestResults(
                    total=total,
                    passed=passed,
                    failed=failed,
                    errors=errors
                )
            
            return None
            
        except Exception as e:
            if self.debug:
                print(f"♣ Error parsing pytest output: {str(e)}")
            return None
    
    def _parse_unittest_output(self, stdout: str, stderr: str) -> Optional[TestResults]:
        """
        Parse unittest output to extract test results.
        
        Args:
            stdout: Standard output from unittest
            stderr: Standard error from unittest
            
        Returns:
            TestResults or None if parsing fails
        """
        try:
            import re
            
            # Look for unittest summary (e.g., "Ran 5 tests in 1.234s")
            total_match = re.search(r'Ran (\d+) test', stderr)
            if not total_match:
                return None
            
            total = int(total_match.group(1))
            
            # Check for failures and errors
            failed = 0
            errors_list = []
            
            # Parse failures
            failure_match = re.search(r'failures=(\d+)', stderr)
            if failure_match:
                failed += int(failure_match.group(1))
            
            # Parse errors
            error_match = re.search(r'errors=(\d+)', stderr)
            if error_match:
                failed += int(error_match.group(1))
            
            # Extract error messages
            error_lines = [line for line in stderr.split('\n') if 'FAIL' in line or 'ERROR' in line]
            errors_list = error_lines[:10]  # Limit to first 10 errors
            
            passed = total - failed
            
            return TestResults(
                total=total,
                passed=passed,
                failed=failed,
                errors=errors_list
            )
            
        except Exception as e:
            if self.debug:
                print(f"♣ Error parsing unittest output: {str(e)}")
            return None
    
    def cleanup(self) -> None:
        """
        Clean up all temporary resources.
        
        Removes all temporary directories and terminates any active subprocesses.
        """
        # Terminate any active subprocesses
        for process in self.active_processes:
            try:
                if process.poll() is None:  # Process still running
                    process.kill()
                    process.wait(timeout=1)
            except Exception as e:
                if self.debug:
                    print(f"♣ Error terminating subprocess: {str(e)}")
        
        self.active_processes.clear()
        
        # Remove all temporary directories
        for temp_dir in self.temp_dirs:
            try:
                if os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir)
                    if self.debug:
                        print(f"♣ Cleaned up temp directory: {temp_dir}")
            except Exception as e:
                if self.debug:
                    print(f"♣ Error cleaning up {temp_dir}: {str(e)}")
        
        self.temp_dirs.clear()
