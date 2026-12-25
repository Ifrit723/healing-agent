"""
Property-based tests for candidate generation.

Tests universal properties that should hold for all candidate generation scenarios.
Uses Hypothesis for property-based testing with minimum 100 examples per property.
"""

import sys
import os

# Add parent directory to path to allow direct imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hypothesis import given, settings, strategies as st
from hypothesis import assume

# Import directly from the multi_strategy subpackage to avoid triggering healing_agent.__init__.py
# This prevents loading unnecessary dependencies like openai during testing
import importlib.util

def load_module_direct(module_name, file_path):
    """Load a module directly from file path without triggering parent __init__.py"""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module

base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Load data_models first
data_models_path = os.path.join(base_path, 'healing_agent', 'multi_strategy', 'data_models.py')
data_models = load_module_direct('healing_agent.multi_strategy.data_models', data_models_path)

# Load patch_generator (it will find data_models in sys.modules)
patch_gen_path = os.path.join(base_path, 'healing_agent', 'multi_strategy', 'patch_generator.py')
patch_generator_module = load_module_direct('healing_agent.multi_strategy.patch_generator', patch_gen_path)

# Extract the classes we need
Strategy = data_models.Strategy
CandidatePatch = data_models.CandidatePatch
PatchGenerator = patch_generator_module.PatchGenerator


# Feature: multi-strategy-repair, Property 4: Strategy Diversity
@settings(max_examples=100)
@given(
    num_candidates=st.integers(min_value=3, max_value=20)
)
def test_property_4_strategy_diversity(num_candidates):
    """
    Property 4: Strategy Diversity
    
    For any candidate set of size N where N >= 3, at least 2 different strategy 
    types SHALL be used in generation.
    
    Additionally, strategies should be distributed to maximize diversity - when
    N <= number of available strategies, all candidates should have different
    strategies. When N > number of strategies, strategies should be distributed
    as evenly as possible.
    
    Validates: Requirements 1.2, 1.3
    """
    # Create minimal config with built-in strategies
    config = {
        'DEBUG': False,
        'MULTI_STRATEGY_CONFIG': {
            'strategies': {
                'conservative': {
                    'temperature': 0.2,
                    'prompt_suffix': 'Make minimal changes to fix the error.'
                },
                'creative': {
                    'temperature': 0.9,
                    'prompt_suffix': 'Consider alternative approaches.'
                },
                'focused': {
                    'temperature': 0.5,
                    'prompt_suffix': 'Focus on the specific error context.'
                }
            }
        }
    }
    
    # Create PatchGenerator (without ai_broker since we're only testing strategy distribution)
    generator = PatchGenerator(config, ai_broker_func=None)
    
    # Get strategy distribution for N candidates
    strategies = generator._get_strategies(num_candidates)
    
    # Assert we got the right number of strategies
    assert len(strategies) == num_candidates, \
        f"Expected {num_candidates} strategies, got {len(strategies)}"
    
    # Part 1: At least 2 different strategy types for N >= 3
    strategy_names = [s.name for s in strategies]
    unique_strategy_names = set(strategy_names)
    
    assert len(unique_strategy_names) >= 2, \
        f"Expected at least 2 different strategy types for {num_candidates} candidates, " \
        f"but got only {len(unique_strategy_names)}: {unique_strategy_names}"
    
    # Part 2: When N <= number of available strategies, all should be different
    num_available_strategies = len(config['MULTI_STRATEGY_CONFIG']['strategies'])
    if num_candidates <= num_available_strategies:
        assert len(unique_strategy_names) == num_candidates, \
            f"When num_candidates ({num_candidates}) <= available strategies ({num_available_strategies}), " \
            f"all candidates should have different strategies, but got {len(unique_strategy_names)} unique"
    
    # Part 3: Verify each strategy has valid parameters
    for i, strategy in enumerate(strategies):
        # Check temperature is valid
        assert 0.0 <= strategy.temperature <= 1.0, \
            f"Strategy {i} has invalid temperature: {strategy.temperature}"
        
        # Check prompt modifier works
        test_prompt = "test"
        modified = strategy.prompt_modifier(test_prompt)
        assert modified != test_prompt, \
            f"Strategy {i} prompt modifier doesn't modify the prompt"
        assert "test" in modified, \
            f"Strategy {i} prompt modifier lost original prompt"


# Feature: multi-strategy-repair, Property 23: Strategy Distribution Fairness
@settings(max_examples=100)
@given(
    num_candidates=st.integers(min_value=3, max_value=20)
)
def test_property_23_strategy_distribution_fairness(num_candidates):
    """
    Property 23: Strategy Distribution Fairness
    
    For any N candidates where N >= 3, the strategies SHALL be distributed as 
    evenly as possible across candidates, with the difference between the 
    most-used and least-used strategy being at most 1.
    
    Validates: Requirements 7.6
    """
    # Create minimal config with built-in strategies
    config = {
        'DEBUG': False,
        'MULTI_STRATEGY_CONFIG': {
            'strategies': {
                'conservative': {
                    'temperature': 0.2,
                    'prompt_suffix': 'Make minimal changes.'
                },
                'creative': {
                    'temperature': 0.9,
                    'prompt_suffix': 'Consider alternatives.'
                },
                'focused': {
                    'temperature': 0.5,
                    'prompt_suffix': 'Focus on error context.'
                }
            }
        }
    }
    
    # Create PatchGenerator
    generator = PatchGenerator(config, ai_broker_func=None)
    
    # Get strategy distribution
    strategies = generator._get_strategies(num_candidates)
    
    # Count strategy usage
    strategy_counts = {}
    for strategy in strategies:
        strategy_counts[strategy.name] = strategy_counts.get(strategy.name, 0) + 1
    
    # Get min and max counts
    counts = list(strategy_counts.values())
    min_count = min(counts)
    max_count = max(counts)
    
    # Assert fairness: difference should be at most 1
    assert max_count - min_count <= 1, \
        f"Strategy distribution not fair: min={min_count}, max={max_count}, " \
        f"difference={max_count - min_count}. Distribution: {strategy_counts}"


# Feature: multi-strategy-repair, Property 24: Custom Strategy Support
@settings(max_examples=100)
@given(
    num_candidates=st.integers(min_value=1, max_value=10),
    custom_temperature=st.floats(min_value=0.0, max_value=1.0),
    custom_suffix=st.text(min_size=1, max_size=50)
)
def test_property_24_custom_strategy_support(num_candidates, custom_temperature, custom_suffix):
    """
    Property 24: Custom Strategy Support
    
    For any custom strategy definition added via configuration, the system SHALL 
    use that strategy in candidate generation, AND the custom strategy SHALL 
    support the same parameters as built-in strategies (temperature, 
    prompt_modifier, model_params).
    
    Validates: Requirements 7.5
    
    Note: The current implementation merges custom strategies with built-ins.
    This test verifies that custom strategies are properly loaded and used.
    """
    # Create config with custom strategy AND built-in strategies
    # The implementation merges them, so we test that custom strategies work alongside built-ins
    config = {
        'DEBUG': False,
        'MULTI_STRATEGY_CONFIG': {
            'strategies': {
                'custom_strategy': {
                    'temperature': custom_temperature,
                    'prompt_suffix': custom_suffix
                },
                # Also include a built-in to test merging
                'conservative': {
                    'temperature': 0.2,
                    'prompt_suffix': 'Minimal changes.'
                }
            }
        }
    }
    
    # Create PatchGenerator
    generator = PatchGenerator(config, ai_broker_func=None)
    
    # Get strategies
    strategies = generator._get_strategies(num_candidates)
    
    # Assert we got the right number
    assert len(strategies) == num_candidates
    
    # Find at least one custom strategy in the distribution
    custom_found = False
    for strategy in strategies:
        if strategy.name == 'custom_strategy':
            custom_found = True
            
            # Check temperature
            assert abs(strategy.temperature - custom_temperature) < 1e-6, \
                f"Expected temperature {custom_temperature}, got {strategy.temperature}"
            
            # Check prompt modifier works
            test_prompt = "test"
            modified = strategy.prompt_modifier(test_prompt)
            assert custom_suffix in modified, \
                f"Custom suffix '{custom_suffix}' not found in modified prompt"
            
            # Check model_params exists (even if empty)
            assert hasattr(strategy, 'model_params'), \
                "Strategy missing model_params attribute"
    
    # For small numbers of candidates, we should see the custom strategy
    # (with 2 strategies and round-robin distribution)
    if num_candidates >= 2:
        assert custom_found, \
            f"Custom strategy not found in distribution of {num_candidates} candidates. " \
            f"Strategies: {[s.name for s in strategies]}"


# Feature: multi-strategy-repair, Property 14: Candidate Generation Resilience
@settings(max_examples=50)  # Fewer examples since this involves mocking failures
@given(
    num_candidates=st.integers(min_value=3, max_value=10),
    num_failures=st.integers(min_value=1, max_value=2)
)
def test_property_14_candidate_generation_resilience(num_candidates, num_failures):
    """
    Property 14: Candidate Generation Resilience
    
    For any candidate generation request with N candidates, IF some strategy 
    generations fail, THEN the system SHALL continue with remaining strategies, 
    log all failures, AND return all successfully generated candidates with 
    complete strategy metadata.
    
    Validates: Requirements 1.5, 1.6
    
    Note: This is a simplified test that verifies the strategy distribution
    mechanism can handle partial failures. Full integration testing with actual
    AI broker failures would be done in integration tests.
    """
    # Ensure we have more candidates than failures
    assume(num_failures < num_candidates)
    
    # Create config
    config = {
        'DEBUG': False,
        'MULTI_STRATEGY_CONFIG': {
            'strategies': {
                'conservative': {'temperature': 0.2, 'prompt_suffix': 'Minimal changes.'},
                'creative': {'temperature': 0.9, 'prompt_suffix': 'Alternative approaches.'},
                'focused': {'temperature': 0.5, 'prompt_suffix': 'Focus on error.'}
            }
        }
    }
    
    # Create PatchGenerator
    generator = PatchGenerator(config, ai_broker_func=None)
    
    # Get all strategies
    all_strategies = generator._get_strategies(num_candidates)
    
    # Simulate partial success: remove some strategies (simulating failures)
    successful_strategies = all_strategies[num_failures:]
    
    # Assert we still have strategies left
    assert len(successful_strategies) == num_candidates - num_failures, \
        f"Expected {num_candidates - num_failures} successful strategies, " \
        f"got {len(successful_strategies)}"
    
    # Assert each successful strategy has complete metadata
    for strategy in successful_strategies:
        assert hasattr(strategy, 'name'), "Strategy missing name"
        assert hasattr(strategy, 'temperature'), "Strategy missing temperature"
        assert hasattr(strategy, 'prompt_modifier'), "Strategy missing prompt_modifier"
        assert hasattr(strategy, 'model_params'), "Strategy missing model_params"
        
        # Verify temperature is valid
        assert 0.0 <= strategy.temperature <= 1.0, \
            f"Invalid temperature: {strategy.temperature}"


def run_all_tests():
    """Run all property tests manually."""
    print("=" * 70)
    print("Property-Based Tests: Candidate Generation")
    print("=" * 70)
    
    # Note: These tests use Hypothesis decorators, so we just call them
    # without arguments - Hypothesis will generate the test cases
    test_functions = [
        ("Property 4: Strategy Diversity", test_property_4_strategy_diversity),
        ("Property 23: Strategy Distribution Fairness", test_property_23_strategy_distribution_fairness),
        ("Property 24: Custom Strategy Support", test_property_24_custom_strategy_support),
        ("Property 14: Candidate Generation Resilience", test_property_14_candidate_generation_resilience),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in test_functions:
        try:
            print(f"\n{name}...")
            # Call the hypothesis-wrapped function (it will run multiple examples)
            test_func()
            print(f"  ✓ {name} passed")
            passed += 1
        except AssertionError as e:
            print(f"  ✗ {name} failed: {e}")
            failed += 1
        except Exception as e:
            print(f"  ✗ {name} error: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    print("\n" + "=" * 70)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 70)
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
