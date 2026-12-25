"""
Patch Generator - Generates multiple candidate patches in parallel using different strategies.
"""

from typing import Dict, Any, List, Callable
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import time
import re

from .data_models import Strategy, CandidatePatch


class PatchGenerator:
    """
    Generates multiple candidate patches in parallel using different strategies.
    
    This class creates N candidate patches by varying temperature, prompt structure,
    and other parameters to explore different solution approaches.
    """
    
    def __init__(self, config: Dict[str, Any], ai_broker_func: Callable):
        """
        Initialize the patch generator.
        
        Args:
            config: Configuration dictionary from healing_agent_config.py
            ai_broker_func: Function to call AI (get_ai_response from ai_broker)
        """
        self.config = config
        self.ai_broker_func = ai_broker_func
        self.multi_strategy_config = config.get('MULTI_STRATEGY_CONFIG', {})
        self.debug = config.get('DEBUG', False)
        
    def generate_candidates(
        self,
        context: Dict[str, Any],
        num_candidates: int,
        timeout: float
    ) -> List[CandidatePatch]:
        """
        Generate N candidate patches in parallel.
        
        Args:
            context: Exception context from exception_handler
            num_candidates: Number of candidates to generate
            timeout: Maximum time for all generation (seconds)
            
        Returns:
            List of successfully generated candidates
        """
        if self.debug:
            print(f"♣ Generating {num_candidates} candidates with {timeout}s timeout")
        
        # Get strategy distribution
        strategies = self._get_strategies(num_candidates)
        
        if self.debug:
            strategy_names = [s.name for s in strategies]
            print(f"♣ Using strategies: {', '.join(strategy_names)}")
        
        # Generate candidates in parallel
        candidates = []
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=num_candidates) as executor:
            # Submit all generation tasks
            futures = {
                executor.submit(self._generate_single_candidate, context, strategy): strategy
                for strategy in strategies
            }
            
            # Collect results with timeout
            for future in futures:
                strategy = futures[future]
                elapsed = time.time() - start_time
                remaining_timeout = max(0.1, timeout - elapsed)
                
                try:
                    candidate = future.result(timeout=remaining_timeout)
                    if candidate:
                        candidates.append(candidate)
                        if self.debug:
                            print(f"♣ Generated candidate with {strategy.name} strategy in {candidate.generation_time:.2f}s")
                except FuturesTimeoutError:
                    print(f"♣ Warning: Candidate generation with {strategy.name} strategy timed out")
                except Exception as e:
                    print(f"♣ Warning: Candidate generation with {strategy.name} strategy failed: {str(e)}")
                    if self.debug:
                        import traceback
                        traceback.print_exc()
        
        if self.debug:
            print(f"♣ Successfully generated {len(candidates)}/{num_candidates} candidates")
        
        return candidates
    
    def _get_strategies(self, num_candidates: int) -> List[Strategy]:
        """
        Get strategy distribution for N candidates.
        
        Distributes strategies evenly across candidates, ensuring at least
        2 different strategy types are used when N >= 3.
        
        Args:
            num_candidates: Number of candidates to generate
            
        Returns:
            List of Strategy objects
        """
        strategy_configs = self.multi_strategy_config.get('strategies', {})
        
        # Built-in strategies with their configurations
        built_in_strategies = {
            'conservative': {
                'temperature': 0.2,
                'prompt_suffix': 'Make minimal changes to fix the error. Preserve the original code structure as much as possible.'
            },
            'creative': {
                'temperature': 0.9,
                'prompt_suffix': 'Consider alternative approaches to solve this error. Think creatively about different solutions.'
            },
            'focused': {
                'temperature': 0.5,
                'prompt_suffix': 'Focus on the specific error context provided. Analyze the error carefully and provide a targeted fix.'
            }
        }
        
        # Merge with config (config overrides built-in)
        for name, config in built_in_strategies.items():
            if name not in strategy_configs:
                strategy_configs[name] = config
        
        # Create Strategy objects
        strategy_list = []
        for name, config in strategy_configs.items():
            temperature = config.get('temperature', 0.5)
            prompt_suffix = config.get('prompt_suffix', '')
            
            # Create prompt modifier function
            def make_modifier(suffix):
                return lambda prompt: prompt + "\n\n" + suffix
            
            strategy = Strategy(
                name=name,
                temperature=temperature,
                prompt_modifier=make_modifier(prompt_suffix),
                model_params={}
            )
            strategy_list.append(strategy)
        
        # Distribute strategies evenly
        strategies = []
        for i in range(num_candidates):
            strategy = strategy_list[i % len(strategy_list)]
            strategies.append(strategy)
        
        return strategies
    
    def _generate_single_candidate(
        self,
        context: Dict[str, Any],
        strategy: Strategy
    ) -> CandidatePatch:
        """
        Generate a single candidate with given strategy.
        
        Args:
            context: Exception context
            strategy: Strategy to use for generation
            
        Returns:
            CandidatePatch or None if generation fails
        """
        start_time = time.time()
        
        try:
            # Prepare base prompt (similar to ai_code_fixer.prepare_fix_prompt)
            base_prompt = self._prepare_base_prompt(context)
            
            # Apply strategy's prompt modifier
            modified_prompt = strategy.prompt_modifier(base_prompt)
            
            # Create temporary config with strategy's temperature
            temp_config = self.config.copy()
            
            # Update temperature based on AI provider
            ai_provider = temp_config.get('AI_PROVIDER', 'openai').lower()
            if ai_provider == 'openai':
                if 'OPENAI' not in temp_config:
                    temp_config['OPENAI'] = {}
                temp_config['OPENAI']['temperature'] = strategy.temperature
            elif ai_provider == 'azure':
                if 'AZURE' not in temp_config:
                    temp_config['AZURE'] = {}
                temp_config['AZURE']['temperature'] = strategy.temperature
            elif ai_provider == 'anthropic':
                if 'ANTHROPIC' not in temp_config:
                    temp_config['ANTHROPIC'] = {}
                temp_config['ANTHROPIC']['temperature'] = strategy.temperature
            elif ai_provider == 'ollama':
                if 'OLLAMA' not in temp_config:
                    temp_config['OLLAMA'] = {}
                temp_config['OLLAMA']['temperature'] = strategy.temperature
            elif ai_provider == 'litellm':
                if 'LITELLM' not in temp_config:
                    temp_config['LITELLM'] = {}
                temp_config['LITELLM']['temperature'] = strategy.temperature
            
            # Call AI broker
            fixed_code = self.ai_broker_func(modified_prompt, temp_config, "code_fixer")
            
            # Remove markdown code block formatting if present
            fixed_code = re.sub(r'^```python\n|^```\n|```$', '', fixed_code, flags=re.MULTILINE)
            
            # Validate syntax
            try:
                compile(fixed_code, '<string>', 'exec')
            except SyntaxError:
                if self.debug:
                    print(f"♣ Warning: Generated code from {strategy.name} has syntax errors")
                return None
            
            generation_time = time.time() - start_time
            
            return CandidatePatch(
                code=fixed_code,
                strategy=strategy,
                generation_time=generation_time,
                metadata={
                    'temperature': strategy.temperature,
                    'ai_provider': ai_provider
                }
            )
            
        except Exception as e:
            if self.debug:
                print(f"♣ Error generating candidate with {strategy.name}: {str(e)}")
            return None
    
    def _prepare_base_prompt(self, context: Dict[str, Any]) -> str:
        """
        Prepare the base prompt for AI (similar to ai_code_fixer.prepare_fix_prompt).
        
        Args:
            context: Exception context
            
        Returns:
            Base prompt string
        """
        function_info = context.get('function_info', {})
        function_args = context.get('function_arguments', {})
        error_info = context.get('error', {})
        
        # Build argument info string
        arg_info = ""
        if function_args:
            arg_info = "\nFunction was called with arguments:\n"
            for arg_name, arg_data in function_args.items():
                arg_info += f"{arg_name}: {arg_data.get('value')} (type: {arg_data.get('type')})\n"
        
        # Build function info string
        func_info = ""
        if function_info:
            func_info = f"""
Function Name: {function_info.get('name')}
Function Signature: {function_info.get('signature')}
Module: {function_info.get('module')}
"""
        
        # Build error details string
        error_details = ""
        if error_info.get('exception_attrs'):
            error_details = "\nDetailed Error Information:\n"
            for attr, value in error_info['exception_attrs'].items():
                error_details += f"{attr}: {value}\n"
        
        # Add traceback frames for context
        traceback_info = ""
        if error_info.get('traceback_frames'):
            traceback_info = "\nTraceback Frames:\n"
            for frame in error_info['traceback_frames']:
                traceback_info += f"File: {frame['filename']}, Line {frame['line_number']}, in {frame['function']}\n"
                traceback_info += f"Code: {frame['code']}\n"
        
        # Include AI hint if available
        ai_hint = ""
        if context.get('ai_hint'):
            ai_hint = f"\nAI Analysis:\n{context['ai_hint']}"
        
        # Add user feedback for rethink requests
        user_feedback_section = ""
        if context.get('is_rethink') and context.get('user_feedback'):
            attempt_num = context.get('rethink_attempt', 1)
            user_feedback_section = f"""
⚠️ RETHINK REQUEST (Attempt #{attempt_num}) ⚠️
Previous solutions were not satisfactory. User feedback:
"{context['user_feedback']}"

IMPORTANT: Try a DIFFERENT approach than before. Consider the user's feedback carefully.
"""
        
        base_prompt = f"""
Fix the following Python code that produced an error, or at least handle the exceptions, add more info that could help debugging next time:

Original Code:
{function_info.get('source_code', '')}

Error Type: {error_info.get('type', '')}
Error Message: {error_info.get('message', '')}
Error Line Number: {error_info.get('line_number', '')}
Error Line: {error_info.get('error_line', '')}

{error_details}
{traceback_info}
{func_info}{arg_info}{ai_hint}
{user_feedback_section}
Return only the fixed code without any explanations or markdown formatting.
Ensure the fixed code maintains the same function name and signature.
Add appropriate error handling where necessary.
"""
        
        return base_prompt
