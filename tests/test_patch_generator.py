"""
Unit tests for PatchGenerator.

Tests cover:
- Conservative strategy parameters (temperature ≤ 0.3)
- Creative strategy parameters (temperature ≥ 0.8)
- Focused strategy parameters (temperature 0.5)
- Custom strategy support
- Parallel generation with mocked AI broker
- Timeout enforcement
- Error handling for failed strategies
"""

import sys
import os
import time
import unittest
from unittest.mock import Mock, patch, MagicMock
from concurrent.futures import TimeoutError as FuturesTimeoutError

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
    
    # Load patch_generator (it will now find data_models in sys.modules)
    patch_gen_path = os.path.join(base_path, 'healing_agent', 'multi_strategy', 'patch_generator.py')
    spec = importlib.util.spec_from_file_location('healing_agent.multi_strategy.patch_generator', patch_gen_path)
    patch_gen = importlib.util.module_from_spec(spec)
    sys.modules['healing_agent.multi_strategy.patch_generator'] = patch_gen
    spec.loader.exec_module(patch_gen)
    
    return data_models, patch_gen

# Load modules
data_models, patch_generator_module = load_multi_strategy_modules()

# Import classes
PatchGenerator = patch_generator_module.PatchGenerator
Strategy = data_models.Strategy
CandidatePatch = data_models.CandidatePatch


class TestPatchGeneratorStrategies(unittest.TestCase):
    """Test strategy parameter configurations."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {
                'strategies': {}
            }
        }
        self.mock_ai_broker = Mock(return_value="def fixed(): pass")
        self.generator = PatchGenerator(self.config, self.mock_ai_broker)
    
    def test_conservative_strategy_temperature(self):
        """Test that conservative strategy uses temperature ≤ 0.3."""
        strategies = self.generator._get_strategies(3)
        
        # Find conservative strategy
        conservative = [s for s in strategies if s.name == 'conservative']
        self.assertTrue(len(conservative) > 0, "Conservative strategy should be present")
        
        for strategy in conservative:
            self.assertLessEqual(
                strategy.temperature, 
                0.3,
                f"Conservative strategy temperature {strategy.temperature} should be ≤ 0.3"
            )
    
    def test_creative_strategy_temperature(self):
        """Test that creative strategy uses temperature ≥ 0.8."""
        strategies = self.generator._get_strategies(3)
        
        # Find creative strategy
        creative = [s for s in strategies if s.name == 'creative']
        self.assertTrue(len(creative) > 0, "Creative strategy should be present")
        
        for strategy in creative:
            self.assertGreaterEqual(
                strategy.temperature,
                0.8,
                f"Creative strategy temperature {strategy.temperature} should be ≥ 0.8"
            )
    
    def test_focused_strategy_temperature(self):
        """Test that focused strategy uses temperature 0.5."""
        strategies = self.generator._get_strategies(3)
        
        # Find focused strategy
        focused = [s for s in strategies if s.name == 'focused']
        self.assertTrue(len(focused) > 0, "Focused strategy should be present")
        
        for strategy in focused:
            self.assertEqual(
                strategy.temperature,
                0.5,
                f"Focused strategy temperature should be 0.5, got {strategy.temperature}"
            )
    
    def test_conservative_strategy_prompt_modifier(self):
        """Test that conservative strategy modifies prompt correctly."""
        strategies = self.generator._get_strategies(1)
        conservative = [s for s in strategies if s.name == 'conservative'][0]
        
        base_prompt = "Fix this code"
        modified = conservative.prompt_modifier(base_prompt)
        
        self.assertIn("Fix this code", modified)
        self.assertIn("minimal", modified.lower())
    
    def test_creative_strategy_prompt_modifier(self):
        """Test that creative strategy modifies prompt correctly."""
        strategies = self.generator._get_strategies(3)
        creative = [s for s in strategies if s.name == 'creative'][0]
        
        base_prompt = "Fix this code"
        modified = creative.prompt_modifier(base_prompt)
        
        self.assertIn("Fix this code", modified)
        self.assertIn("alternative", modified.lower())
    
    def test_focused_strategy_prompt_modifier(self):
        """Test that focused strategy modifies prompt correctly."""
        strategies = self.generator._get_strategies(3)
        focused = [s for s in strategies if s.name == 'focused'][0]
        
        base_prompt = "Fix this code"
        modified = focused.prompt_modifier(base_prompt)
        
        self.assertIn("Fix this code", modified)
        self.assertIn("focus", modified.lower())


class TestCustomStrategySupport(unittest.TestCase):
    """Test custom strategy definitions via configuration."""
    
    def test_custom_strategy_from_config(self):
        """Test that custom strategies can be defined in config."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {
                'strategies': {
                    'custom_strategy': {
                        'temperature': 0.6,
                        'prompt_suffix': 'Use custom approach.'
                    }
                }
            }
        }
        
        mock_ai_broker = Mock(return_value="def fixed(): pass")
        generator = PatchGenerator(config, mock_ai_broker)
        
        strategies = generator._get_strategies(1)
        
        # Should include custom strategy
        custom = [s for s in strategies if s.name == 'custom_strategy']
        self.assertTrue(len(custom) > 0, "Custom strategy should be present")
        self.assertEqual(custom[0].temperature, 0.6)
    
    def test_custom_strategy_overrides_builtin(self):
        """Test that custom strategy config overrides built-in strategies."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {
                'strategies': {
                    'conservative': {
                        'temperature': 0.1,  # Override default 0.2
                        'prompt_suffix': 'Custom conservative prompt.'
                    }
                }
            }
        }
        
        mock_ai_broker = Mock(return_value="def fixed(): pass")
        generator = PatchGenerator(config, mock_ai_broker)
        
        strategies = generator._get_strategies(1)
        conservative = [s for s in strategies if s.name == 'conservative'][0]
        
        self.assertEqual(conservative.temperature, 0.1)
    
    def test_multiple_custom_strategies(self):
        """Test that multiple custom strategies can be defined."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {
                'strategies': {
                    'custom1': {
                        'temperature': 0.3,
                        'prompt_suffix': 'Custom 1'
                    },
                    'custom2': {
                        'temperature': 0.7,
                        'prompt_suffix': 'Custom 2'
                    }
                }
            }
        }
        
        mock_ai_broker = Mock(return_value="def fixed(): pass")
        generator = PatchGenerator(config, mock_ai_broker)
        
        strategies = generator._get_strategies(5)
        strategy_names = [s.name for s in strategies]
        
        self.assertIn('custom1', strategy_names)
        self.assertIn('custom2', strategy_names)


class TestParallelGeneration(unittest.TestCase):
    """Test parallel candidate generation with mocked AI broker."""
    
    def test_parallel_generation_success(self):
        """Test that candidates are generated in parallel."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {}
        }
        
        # Mock AI broker that returns different code each time (thread-safe)
        import threading
        lock = threading.Lock()
        call_count = [0]
        def mock_ai_broker(prompt, config, mode):
            with lock:
                call_count[0] += 1
                count = call_count[0]
            time.sleep(0.1)  # Simulate AI call delay
            return f"def fixed_{count}(): pass"
        
        generator = PatchGenerator(config, mock_ai_broker)
        
        context = {
            'function_info': {
                'name': 'test_func',
                'source_code': 'def test_func(): return 1/0',
                'signature': 'test_func()',
                'module': 'test'
            },
            'error': {
                'type': 'ZeroDivisionError',
                'message': 'division by zero'
            }
        }
        
        start_time = time.time()
        candidates = generator.generate_candidates(context, num_candidates=3, timeout=10.0)
        elapsed = time.time() - start_time
        
        # Should generate 3 candidates
        self.assertEqual(len(candidates), 3)
        
        # Parallel execution should be faster than sequential (3 * 0.1 = 0.3s)
        # With parallel execution, should be closer to 0.1s
        self.assertLess(elapsed, 0.25, "Parallel execution should be faster than sequential")
        
        # Each candidate should have different code
        codes = [c.code for c in candidates]
        self.assertEqual(len(set(codes)), 3, "Each candidate should be unique")
    
    def test_parallel_generation_with_different_strategies(self):
        """Test that different strategies are used in parallel generation."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {}
        }
        
        mock_ai_broker = Mock(return_value="def fixed(): pass")
        generator = PatchGenerator(config, mock_ai_broker)
        
        context = {
            'function_info': {
                'name': 'test_func',
                'source_code': 'def test_func(): return 1/0',
                'signature': 'test_func()',
                'module': 'test'
            },
            'error': {
                'type': 'ZeroDivisionError',
                'message': 'division by zero'
            }
        }
        
        candidates = generator.generate_candidates(context, num_candidates=5, timeout=10.0)
        
        # Should have at least 2 different strategy types
        strategy_names = [c.strategy.name for c in candidates]
        unique_strategies = set(strategy_names)
        self.assertGreaterEqual(len(unique_strategies), 2, "Should use at least 2 different strategies")
    
    def test_ai_broker_called_with_correct_temperature(self):
        """Test that AI broker is called with strategy-specific temperature."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {}
        }
        
        # Track temperatures as they're called (not from config after the fact)
        temperatures_called = []
        def tracking_ai_broker(prompt, config, mode):
            if 'OPENAI' in config and 'temperature' in config['OPENAI']:
                temperatures_called.append(config['OPENAI']['temperature'])
            return "def fixed(): pass"
        
        generator = PatchGenerator(config, tracking_ai_broker)
        
        context = {
            'function_info': {
                'name': 'test_func',
                'source_code': 'def test_func(): return 1/0',
                'signature': 'test_func()',
                'module': 'test'
            },
            'error': {
                'type': 'ZeroDivisionError',
                'message': 'division by zero'
            }
        }
        
        # Generate 6 candidates to ensure all 3 strategies are used at least twice
        candidates = generator.generate_candidates(context, num_candidates=6, timeout=10.0)
        
        # Should have at least 2 different temperatures (conservative, creative, focused)
        unique_temps = set(temperatures_called)
        self.assertGreaterEqual(
            len(unique_temps), 
            2, 
            f"Should use at least 2 different temperatures, got {unique_temps} from calls {temperatures_called}"
        )


class TestTimeoutEnforcement(unittest.TestCase):
    """Test timeout enforcement for candidate generation."""
    
    def test_generation_timeout_enforced(self):
        """Test that generation respects timeout."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {}
        }
        
        # Mock AI broker that takes too long
        def slow_ai_broker(prompt, config, mode):
            time.sleep(2.0)  # Takes 2 seconds
            return "def fixed(): pass"
        
        generator = PatchGenerator(config, slow_ai_broker)
        
        context = {
            'function_info': {
                'name': 'test_func',
                'source_code': 'def test_func(): return 1/0',
                'signature': 'test_func()',
                'module': 'test'
            },
            'error': {
                'type': 'ZeroDivisionError',
                'message': 'division by zero'
            }
        }
        
        start_time = time.time()
        candidates = generator.generate_candidates(context, num_candidates=3, timeout=1.0)
        elapsed = time.time() - start_time
        
        # Should timeout and return fewer candidates
        self.assertLess(len(candidates), 3, "Should timeout and return fewer candidates")
        
        # Should not exceed timeout by much (allow 1.5 second grace period for thread cleanup)
        self.assertLess(elapsed, 2.5, "Should respect timeout")
    
    def test_partial_success_on_timeout(self):
        """Test that successfully generated candidates are returned even if some timeout."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {}
        }
        
        # Mock AI broker that is fast for first call, slow for others
        call_count = [0]
        def variable_speed_ai_broker(prompt, config, mode):
            call_count[0] += 1
            if call_count[0] == 1:
                time.sleep(0.1)  # Fast
            else:
                time.sleep(5.0)  # Slow
            return f"def fixed_{call_count[0]}(): pass"
        
        generator = PatchGenerator(config, variable_speed_ai_broker)
        
        context = {
            'function_info': {
                'name': 'test_func',
                'source_code': 'def test_func(): return 1/0',
                'signature': 'test_func()',
                'module': 'test'
            },
            'error': {
                'type': 'ZeroDivisionError',
                'message': 'division by zero'
            }
        }
        
        candidates = generator.generate_candidates(context, num_candidates=3, timeout=1.0)
        
        # Should return at least the fast one
        self.assertGreaterEqual(len(candidates), 1, "Should return successfully generated candidates")


class TestErrorHandling(unittest.TestCase):
    """Test error handling for failed strategies."""
    
    def test_continue_on_single_strategy_failure(self):
        """Test that generation continues when one strategy fails."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {}
        }
        
        # Mock AI broker that fails on first call, succeeds on others
        call_count = [0]
        def failing_ai_broker(prompt, config, mode):
            call_count[0] += 1
            if call_count[0] == 1:
                raise Exception("AI provider error")
            return f"def fixed_{call_count[0]}(): pass"
        
        generator = PatchGenerator(config, failing_ai_broker)
        
        context = {
            'function_info': {
                'name': 'test_func',
                'source_code': 'def test_func(): return 1/0',
                'signature': 'test_func()',
                'module': 'test'
            },
            'error': {
                'type': 'ZeroDivisionError',
                'message': 'division by zero'
            }
        }
        
        candidates = generator.generate_candidates(context, num_candidates=3, timeout=10.0)
        
        # Should return 2 candidates (1 failed, 2 succeeded)
        self.assertEqual(len(candidates), 2, "Should continue with remaining strategies")
    
    def test_handle_syntax_error_in_generated_code(self):
        """Test that candidates with syntax errors are filtered out."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {}
        }
        
        # Mock AI broker that returns invalid syntax
        call_count = [0]
        def syntax_error_ai_broker(prompt, config, mode):
            call_count[0] += 1
            if call_count[0] == 1:
                return "def invalid syntax here"  # Invalid syntax
            return f"def fixed_{call_count[0]}(): pass"
        
        generator = PatchGenerator(config, syntax_error_ai_broker)
        
        context = {
            'function_info': {
                'name': 'test_func',
                'source_code': 'def test_func(): return 1/0',
                'signature': 'test_func()',
                'module': 'test'
            },
            'error': {
                'type': 'ZeroDivisionError',
                'message': 'division by zero'
            }
        }
        
        candidates = generator.generate_candidates(context, num_candidates=3, timeout=10.0)
        
        # Should filter out the invalid candidate
        self.assertEqual(len(candidates), 2, "Should filter out candidates with syntax errors")
        
        # All returned candidates should have valid syntax
        for candidate in candidates:
            try:
                compile(candidate.code, '<string>', 'exec')
            except SyntaxError:
                self.fail(f"Candidate has syntax error: {candidate.code}")
    
    def test_all_strategies_fail(self):
        """Test behavior when all strategies fail."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {}
        }
        
        # Mock AI broker that always fails
        def always_failing_ai_broker(prompt, config, mode):
            raise Exception("AI provider error")
        
        generator = PatchGenerator(config, always_failing_ai_broker)
        
        context = {
            'function_info': {
                'name': 'test_func',
                'source_code': 'def test_func(): return 1/0',
                'signature': 'test_func()',
                'module': 'test'
            },
            'error': {
                'type': 'ZeroDivisionError',
                'message': 'division by zero'
            }
        }
        
        candidates = generator.generate_candidates(context, num_candidates=3, timeout=10.0)
        
        # Should return empty list
        self.assertEqual(len(candidates), 0, "Should return empty list when all strategies fail")
    
    def test_markdown_code_block_removal(self):
        """Test that markdown code blocks are removed from generated code."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {}
        }
        
        # Mock AI broker that returns code with markdown
        def markdown_ai_broker(prompt, config, mode):
            return "```python\ndef fixed(): pass\n```"
        
        generator = PatchGenerator(config, markdown_ai_broker)
        
        context = {
            'function_info': {
                'name': 'test_func',
                'source_code': 'def test_func(): return 1/0',
                'signature': 'test_func()',
                'module': 'test'
            },
            'error': {
                'type': 'ZeroDivisionError',
                'message': 'division by zero'
            }
        }
        
        candidates = generator.generate_candidates(context, num_candidates=1, timeout=10.0)
        
        self.assertEqual(len(candidates), 1)
        # Should not contain markdown
        self.assertNotIn("```", candidates[0].code)
        self.assertIn("def fixed(): pass", candidates[0].code)


class TestStrategyDistribution(unittest.TestCase):
    """Test strategy distribution across candidates."""
    
    def test_even_distribution_of_strategies(self):
        """Test that strategies are distributed evenly."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {}
        }
        
        mock_ai_broker = Mock(return_value="def fixed(): pass")
        generator = PatchGenerator(config, mock_ai_broker)
        
        # Test with 6 candidates (should distribute evenly across 3 built-in strategies)
        strategies = generator._get_strategies(6)
        strategy_names = [s.name for s in strategies]
        
        # Count occurrences
        from collections import Counter
        counts = Counter(strategy_names)
        
        # Each strategy should appear exactly twice
        for count in counts.values():
            self.assertEqual(count, 2, "Strategies should be distributed evenly")
    
    def test_strategy_distribution_with_remainder(self):
        """Test strategy distribution when num_candidates is not divisible by num_strategies."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {}
        }
        
        mock_ai_broker = Mock(return_value="def fixed(): pass")
        generator = PatchGenerator(config, mock_ai_broker)
        
        # Test with 5 candidates (3 built-in strategies)
        strategies = generator._get_strategies(5)
        strategy_names = [s.name for s in strategies]
        
        # Count occurrences
        from collections import Counter
        counts = Counter(strategy_names)
        
        # Difference between max and min should be at most 1
        max_count = max(counts.values())
        min_count = min(counts.values())
        self.assertLessEqual(max_count - min_count, 1, "Distribution should be fair")


class TestCandidateMetadata(unittest.TestCase):
    """Test that candidate metadata is properly populated."""
    
    def test_candidate_has_generation_time(self):
        """Test that candidates include generation time."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {}
        }
        
        def timed_ai_broker(prompt, config, mode):
            time.sleep(0.1)
            return "def fixed(): pass"
        
        generator = PatchGenerator(config, timed_ai_broker)
        
        context = {
            'function_info': {
                'name': 'test_func',
                'source_code': 'def test_func(): return 1/0',
                'signature': 'test_func()',
                'module': 'test'
            },
            'error': {
                'type': 'ZeroDivisionError',
                'message': 'division by zero'
            }
        }
        
        candidates = generator.generate_candidates(context, num_candidates=1, timeout=10.0)
        
        self.assertEqual(len(candidates), 1)
        self.assertGreater(candidates[0].generation_time, 0.0)
        self.assertGreater(candidates[0].generation_time, 0.09)  # Should be at least 0.1s
    
    def test_candidate_has_strategy_metadata(self):
        """Test that candidates include strategy information."""
        config = {
            'DEBUG': False,
            'AI_PROVIDER': 'openai',
            'MULTI_STRATEGY_CONFIG': {}
        }
        
        mock_ai_broker = Mock(return_value="def fixed(): pass")
        generator = PatchGenerator(config, mock_ai_broker)
        
        context = {
            'function_info': {
                'name': 'test_func',
                'source_code': 'def test_func(): return 1/0',
                'signature': 'test_func()',
                'module': 'test'
            },
            'error': {
                'type': 'ZeroDivisionError',
                'message': 'division by zero'
            }
        }
        
        candidates = generator.generate_candidates(context, num_candidates=3, timeout=10.0)
        
        for candidate in candidates:
            self.assertIsNotNone(candidate.strategy)
            self.assertIsNotNone(candidate.strategy.name)
            self.assertIsNotNone(candidate.strategy.temperature)
            self.assertIn('temperature', candidate.metadata)
            self.assertIn('ai_provider', candidate.metadata)


if __name__ == '__main__':
    unittest.main()
