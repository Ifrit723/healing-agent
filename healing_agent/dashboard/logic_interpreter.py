"""
Logic Interpreter
Uses AI to interpret what the code does and confirm understanding.
"""

from typing import Dict, Any


class LogicInterpreter:
    """
    Uses AI to interpret code logic and generate human-readable explanations.
    """
    
    def __init__(self, config: Dict[str, Any], ai_broker):
        """
        Initialize logic interpreter.
        
        Args:
            config: Configuration dictionary
            ai_broker: AI broker function for LLM calls
        """
        self.config = config
        self.ai_broker = ai_broker
        self.debug = config.get('DEBUG', False)
    
    def interpret(self, code: str, function_name: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate AI interpretation of code logic.
        
        Args:
            code: Python code to interpret
            function_name: Name of the function
            context: Exception context with original error info
            
        Returns:
            Dictionary with:
            - interpretation: Single paragraph explanation
            - confidence: Confidence score (0.0 to 1.0)
            - key_logic: List of key logical steps
            - score: Interpretation quality score
        """
        result = {
            'interpretation': '',
            'confidence': 0.0,
            'key_logic': [],
            'score': 0.0
        }
        
        try:
            # Build interpretation prompt
            prompt = self._build_interpretation_prompt(code, function_name, context)
            
            # Use 'analyzer' role so AI returns explanation, not code
            try:
                response = self.ai_broker(prompt, self.config, "analyzer")
            except Exception as ai_error:
                if self.debug:
                    print(f"♣ Logic Interpretation: AI call failed - {str(ai_error)}")
                raise
            
            # Parse response
            result = self._parse_interpretation(response)
            
            if self.debug:
                print(f"♣ Logic Interpretation: confidence={result['confidence']:.2f}, "
                      f"score={result['score']:.3f}")
            
        except Exception as e:
            # Fallback interpretation
            result['interpretation'] = (
                f"The function '{function_name}' processes input and returns output. "
                f"Unable to generate detailed interpretation due to: {str(e)}"
            )
            result['confidence'] = 0.5
            result['score'] = 0.15  # Low score for fallback
            
            if self.debug:
                print(f"♣ Logic Interpretation: Error - {str(e)}")
        
        return result
    
    def _build_interpretation_prompt(
        self,
        code: str,
        function_name: str,
        context: Dict[str, Any]
    ) -> str:
        """Build prompt for AI interpretation."""
        
        original_error = context.get('error', {})
        error_type = original_error.get('type', 'Unknown')
        error_message = original_error.get('message', '')
        
        prompt = f"""Analyze this Python function and explain what it does in ONE clear paragraph (max 150 words).

Function Name: {function_name}
Original Error: {error_type}: {error_message}

Code:
```python
{code}
```

Provide your response in this format:

INTERPRETATION:
[Single paragraph explaining what the function does, its purpose, and how it handles the original error]

CONFIDENCE: [0.0 to 1.0 - how confident are you in this interpretation]

KEY_LOGIC:
1. [First key logical step]
2. [Second key logical step]
3. [Third key logical step]

Focus on:
- What the function's PURPOSE is
- How it HANDLES the error that was fixed
- What INPUTS it expects and OUTPUTS it produces
- Key LOGIC steps in plain English
"""
        return prompt
    
    def _parse_interpretation(self, response: str) -> Dict[str, Any]:
        """Parse AI response into structured format."""
        
        result = {
            'interpretation': '',
            'confidence': 0.5,
            'key_logic': [],
            'score': 0.0
        }
        
        lines = response.strip().split('\n')
        current_section = None
        interpretation_lines = []
        
        for line in lines:
            line = line.strip()
            # Normalise section headers — strip markdown bold markers and trailing colons
            clean = line.replace('**', '').replace('*', '').rstrip(':').strip().upper()

            if clean == 'INTERPRETATION':
                current_section = 'interpretation'
                # Inline text after the header (e.g. "INTERPRETATION: foo")
                if ':' in line:
                    inline = line.split(':', 1)[1].strip().replace('**', '')
                    if inline:
                        interpretation_lines.append(inline)
                continue
            elif clean == 'CONFIDENCE' or clean.startswith('CONFIDENCE'):
                current_section = 'confidence'
                try:
                    conf_str = line.split(':', 1)[1].strip() if ':' in line else line
                    import re
                    match = re.search(r'(\d+\.?\d*)', conf_str)
                    if match:
                        result['confidence'] = float(match.group(1))
                        if result['confidence'] > 1.0:
                            result['confidence'] = result['confidence'] / 100.0
                except:
                    result['confidence'] = 0.5
                continue
            elif clean in ('KEY_LOGIC', 'KEY LOGIC', 'KEYLOGIC'):
                current_section = 'key_logic'
                continue
            
            # Process content based on current section
            if current_section == 'interpretation' and line:
                interpretation_lines.append(line)
            elif current_section == 'key_logic' and line:
                # Remove numbering and add to key logic
                cleaned = line.lstrip('0123456789.-) ').strip()
                if cleaned:
                    result['key_logic'].append(cleaned)
        
        # Join interpretation lines
        result['interpretation'] = ' '.join(interpretation_lines)

        # If structured parsing found nothing but the response is substantial, use it raw
        if not result['interpretation'] and len(response.strip()) > 50:
            # Strip markdown code fences and use first 400 chars as interpretation
            import re
            clean_resp = re.sub(r'```[\s\S]*?```', '', response).strip()
            clean_resp = re.sub(r'\*\*|\*|#{1,6} ', '', clean_resp)
            result['interpretation'] = clean_resp[:400].strip()
            result['confidence'] = 0.7  # reasonable confidence for raw response
        
        # Calculate score based on quality
        result['score'] = self._calculate_interpretation_score(result)
        
        return result
    
    def _calculate_interpretation_score(self, result: Dict[str, Any]) -> float:
        """
        Calculate interpretation quality score.
        
        Score factors:
        - Has interpretation text: 0.4
        - Confidence level: 0.3
        - Has key logic steps: 0.3
        """
        score = 0.0
        
        # Has interpretation
        if len(result['interpretation']) > 50:
            score += 0.4
        elif len(result['interpretation']) > 0:
            score += 0.2
        
        # Confidence contribution
        score += result['confidence'] * 0.3
        
        # Has key logic steps
        if len(result['key_logic']) >= 3:
            score += 0.3
        elif len(result['key_logic']) > 0:
            score += 0.15
        
        return min(1.0, score)
