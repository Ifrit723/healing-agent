"""
Algorithm Generator
Converts code into step-by-step English algorithm (max 10 steps).
"""

from typing import Dict, Any, List


class AlgorithmGenerator:
    """
    Generates human-readable step-by-step algorithms from code.
    """
    
    def __init__(self, config: Dict[str, Any], ai_broker):
        """
        Initialize algorithm generator.
        
        Args:
            config: Configuration dictionary
            ai_broker: AI broker function for LLM calls
        """
        self.config = config
        self.ai_broker = ai_broker
        self.debug = config.get('DEBUG', False)
    
    def generate(self, code: str, function_name: str) -> Dict[str, Any]:
        """
        Generate step-by-step algorithm from code.
        
        Args:
            code: Python code
            function_name: Name of the function
            
        Returns:
            Dictionary with:
            - steps: List of algorithm steps (max 10)
            - summary: One-line summary
            - score: Quality score (0.0 to 1.0)
        """
        result = {
            'steps': [],
            'summary': '',
            'score': 0.0
        }
        
        try:
            # Build prompt for AI
            prompt = self._build_algorithm_prompt(code, function_name)
            
            # Use 'analyzer' role so AI returns explanation, not code
            response = self.ai_broker(prompt, self.config, "analyzer")
            
            # Parse response
            result = self._parse_algorithm(response)
            
            # Calculate score
            result['score'] = self._calculate_score(result)
            
            if self.debug:
                print(f"♣ Algorithm Generation: {len(result['steps'])} steps, score={result['score']:.3f}")
            
        except Exception as e:
            # Fallback algorithm
            result['steps'] = [
                f"1. Function '{function_name}' receives input parameters",
                "2. Processes the input data",
                "3. Returns the result"
            ]
            result['summary'] = f"Function that processes input and returns output"
            result['score'] = 0.3
            
            if self.debug:
                print(f"♣ Algorithm Generation: Error - {str(e)}")
        
        return result
    
    def _build_algorithm_prompt(self, code: str, function_name: str) -> str:
        """Build prompt for algorithm generation."""
        
        prompt = f"""Convert this Python function into a step-by-step algorithm in plain English.

Function Name: {function_name}

Code:
```python
{code}
```

Requirements:
- Maximum 10 steps
- Each step should be clear and concise
- Use simple English, no code
- Number each step (1., 2., 3., etc.)
- Focus on WHAT the code does, not HOW it's implemented

Provide your response in this format:

SUMMARY: [One-line summary of what the function does]

STEPS:
1. [First step]
2. [Second step]
3. [Third step]
...
[Up to 10 steps maximum]

Example format:
SUMMARY: Calculates the average of a list of numbers

STEPS:
1. Receive a list of numbers as input
2. Check if the list is empty
3. If empty, return 0
4. Calculate the sum of all numbers
5. Divide the sum by the count of numbers
6. Return the average value
"""
        return prompt
    
    def _parse_algorithm(self, response: str) -> Dict[str, Any]:
        """Parse AI response into structured algorithm."""
        
        result = {
            'steps': [],
            'summary': '',
            'score': 0.0
        }
        
        lines = response.strip().split('\n')
        current_section = None
        
        for line in lines:
            line = line.strip()
            
            if line.startswith('SUMMARY:'):
                current_section = 'summary'
                summary_text = line.split(':', 1)[1].strip() if ':' in line else ''
                if summary_text:
                    result['summary'] = summary_text
                continue
            elif line.startswith('STEPS:'):
                current_section = 'steps'
                continue
            
            # Process steps
            if current_section == 'steps' and line:
                # Check if line starts with a number
                if line and (line[0].isdigit() or line.startswith('-') or line.startswith('•')):
                    # Remove numbering and clean
                    cleaned = line.lstrip('0123456789.-•) ').strip()
                    if cleaned and len(result['steps']) < 10:
                        result['steps'].append(cleaned)
        
        # Fallback: If no steps found, try to extract any numbered lines
        if not result['steps']:
            for line in lines:
                line = line.strip()
                if line and len(line) > 3:
                    # Look for patterns like "1.", "1)", "- ", etc.
                    if line[0].isdigit() or line.startswith('-') or line.startswith('•'):
                        cleaned = line.lstrip('0123456789.-•) ').strip()
                        if cleaned and len(result['steps']) < 10:
                            result['steps'].append(cleaned)
        
        # If still no steps, create basic steps from summary
        if not result['steps'] and result['summary']:
            result['steps'] = [result['summary']]
        
        # If no summary found, create one from first step
        if not result['summary'] and result['steps']:
            result['summary'] = result['steps'][0][:100]
        
        return result
    
    def _calculate_score(self, result: Dict[str, Any]) -> float:
        """
        Calculate algorithm quality score.
        
        Score factors:
        - Has summary: 0.2
        - Number of steps (3-10 is ideal): 0.5
        - Step quality (length, clarity): 0.3
        """
        score = 0.0
        
        # Has summary
        if result['summary']:
            score += 0.2
        
        # Number of steps
        num_steps = len(result['steps'])
        if 3 <= num_steps <= 10:
            score += 0.5
        elif num_steps > 0:
            score += 0.25
        
        # Step quality (average length should be reasonable)
        if result['steps']:
            avg_length = sum(len(step) for step in result['steps']) / len(result['steps'])
            if 20 <= avg_length <= 150:
                score += 0.3
            elif avg_length > 0:
                score += 0.15
        
        return min(1.0, score)
