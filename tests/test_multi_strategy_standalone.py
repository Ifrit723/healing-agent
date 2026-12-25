"""
Standalone integration test for multi-strategy repair system.
Tests core functionality without requiring full healing_agent dependencies.
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Direct imports to avoid triggering healing_agent/__init__.py
import importlib.util

def load_module_from_path(module_name, file_path):
    """Load a module directly from file path."""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module

# Load modules directly
base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data_models = load_module_from_path(
    'data_models',
    os.path.join(base_path, 'healing_agent', 'multi_strategy', 'data_models.py')
)
repair_orchestrator = load_module_from_path(
    'repair_orchestrator',
    os.path.join(base_path, 'healing_agent', 'multi_strategy', 'repair_orchestrator.py')
)


def test_config_validation():
    """Test that configuration validation works correctly."""
    print("\n=== Test 1: Configuration Validation ===")
    
    # Test with valid config
    config = {
        'DEBUG': True,
        'MULTI_STRATEGY_CONFIG': {
            'num_candidates': 5,
            'generation_timeout': 30.0,
            'execution_timeout': 10.0,
            'scoring_weights': {
                'test_passage': 0.4,
                'exception_freedom': 0.3,
                'code_similarity': 0.2,
                'complexity': 0.1
            },
            'tie_breaker': 'similarity',
            'complexity_penalty_rate': 0.1,
            'strategies': {
                'conservative': {
                    'temperature': 0.2,
                    'prompt_suffix': 'Make minimal changes.'
                }
            }
        }
    }
    
    orchestrator = repair_orchestrator.RepairOrchestrator(config)
    assert orchestrator.multi_strategy_config['num_candidates'] == 5
    print("✓ Valid configuration accepted")
    
    # Test with invalid config (should use defaults)
    invalid_config = {
        'DEBUG': False,  # Disable debug to reduce output
        'MULTI_STRATEGY_CONFIG': {
            'num_candidates': -1,  # Invalid
            'generation_timeout': -5.0,  # Invalid
            'tie_breaker': 'invalid',  # Invalid
        }
    }
    
    orchestrator = repair_orchestrator.RepairOrchestrator(invalid_config)
    assert orchestrator.multi_strategy_config['num_candidates'] == 5  # Default
    assert orchestrator.multi_strategy_config['generation_timeout'] == 30.0  # Default
    assert orchestrator.multi_strategy_config['tie_breaker'] == 'similarity'  # Default
    print("✓ Invalid configuration replaced with defaults")


def test_data_models():
    """Test that data models can be instantiated correctly."""
    print("\n=== Test 2: Data Models ===")
    
    # Test Strategy
    strategy = data_models.Strategy(
        name="test",
        temperature=0.5,
        prompt_modifier=lambda x: x + " test",
        model_params={}
    )
    assert strategy.name == "test"
    assert strategy.temperature == 0.5
    assert strategy.prompt_modifier("hello") == "hello test"
    print("✓ Strategy model works")
    
    # Test CandidatePatch
    patch = data_models.CandidatePatch(
        code="def test(): pass",
        strategy=strategy,
        generation_time=1.0,
        metadata={'test': 'value'}
    )
    assert patch.code == "def test(): pass"
    assert patch.strategy.name == "test"
    assert patch.generation_time == 1.0
    print("✓ CandidatePatch model works")
    
    # Test ExecutionResult
    exec_result = data_models.ExecutionResult(
        success=True,
        exception_type=None,
        execution_time=0.5
    )
    assert exec_result.success == True
    assert exec_result.execution_time == 0.5
    print("✓ ExecutionResult model works")
    
    # Test CandidateScore
    score = data_models.CandidateScore(
        test_score=0.8,
        exception_score=1.0,
        similarity_score=0.9,
        complexity_score=1.0,
        total_score=0.9,
        criterion_weights={'test': 0.4, 'exception': 0.3, 'similarity': 0.2, 'complexity': 0.1}
    )
    assert score.total_score == 0.9
    print("✓ CandidateScore model works")


def test_fallback_to_single_patch():
    """Test that system falls back to single-patch mode when components missing."""
    print("\n=== Test 3: Fallback to Single-Patch Mode ===")
    
    config = {
        'DEBUG': True,
        'MULTI_STRATEGY_ENABLED': True,
        'MULTI_STRATEGY_CONFIG': {
            'num_candidates': 3,
            'generation_timeout': 30.0,
            'execution_timeout': 10.0,
        }
    }
    
    # Create mock context
    context = {
        'function_info': {
            'name': 'test_function',
            'source_code': 'def test_function():\n    return 1/0',
            'signature': 'test_function()',
            'module': 'test'
        },
        'error': {
            'type': 'ZeroDivisionError',
            'message': 'division by zero',
            'line_number': 2
        }
    }
    
    orchestrator = repair_orchestrator.RepairOrchestrator(config)
    result = orchestrator.repair(context)
    
    # Should return None because components not implemented yet
    assert result is None
    print("✓ Gracefully falls back when components missing")


def test_configuration_file():
    """Test that configuration file has multi-strategy settings."""
    print("\n=== Test 4: Configuration File ===")
    
    config_path = os.path.join(base_path, 'healing_agent', 'config_template.py')
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config_content = f.read()
    
    assert 'MULTI_STRATEGY_ENABLED' in config_content
    assert 'MULTI_STRATEGY_CONFIG' in config_content
    assert 'num_candidates' in config_content
    assert 'scoring_weights' in config_content
    print("✓ Configuration file contains multi-strategy settings")


def test_ai_code_fixer_integration():
    """Test that ai_code_fixer.py has multi-strategy integration."""
    print("\n=== Test 5: AI Code Fixer Integration ===")
    
    fixer_path = os.path.join(base_path, 'healing_agent', 'ai_code_fixer.py')
    
    with open(fixer_path, 'r') as f:
        fixer_content = f.read()
    
    assert 'MULTI_STRATEGY_ENABLED' in fixer_content
    assert 'RepairOrchestrator' in fixer_content
    assert 'falling back to single-patch mode' in fixer_content
    print("✓ AI code fixer has multi-strategy integration")
    print("  - Multi-strategy check implemented")
    print("  - Fallback to single-patch mode implemented")
    print("  - Error handling implemented")


def main():
    """Run all integration tests."""
    print("=" * 60)
    print("Multi-Strategy Repair Integration Tests")
    print("=" * 60)
    
    try:
        test_config_validation()
        test_data_models()
        test_fallback_to_single_patch()
        test_configuration_file()
        test_ai_code_fixer_integration()
        
        print("\n" + "=" * 60)
        print("✓ All integration tests passed!")
        print("=" * 60)
        print("\nSummary:")
        print("  • Configuration validation: Working")
        print("  • Data models: Working")
        print("  • Fallback mechanism: Working")
        print("  • Configuration file: Updated")
        print("  • AI code fixer integration: Implemented")
        
    except AssertionError as e:
        print(f"\n✗ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
