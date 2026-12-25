from typing import Dict
import time
import httpx
import requests
import openai
from functools import wraps

def handle_connection_errors(provider_name: str):
    """Simple decorator to handle connection errors with basic logging"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except (
                httpx.ConnectError,
                requests.exceptions.ConnectionError,
                requests.exceptions.Timeout,
                ConnectionError,
                TimeoutError
            ) as e:
                print(f"♣ Connection error in {provider_name}: {str(e)}")
                # Wait briefly before retrying
                time.sleep(2)
                try:
                    return func(*args, **kwargs)
                except Exception as retry_error:
                    print(f"♣ Retry failed for {provider_name}: {str(retry_error)}")
                    raise
            except openai.APIConnectionError as e:
                if 'OpenAI' in provider_name or 'Azure' in provider_name:
                    print(f"♣ Connection error in {provider_name}: {str(e)}")
                    # Wait briefly before retrying
                    time.sleep(2)
                    try:
                        return func(*args, **kwargs)
                    except Exception as retry_error:
                        print(f"♣ Retry failed for {provider_name}: {str(retry_error)}")
                        raise
                else:
                    raise
            except Exception as e:
                print(f"♣ Unexpected error in {provider_name}: {str(e)}")
                raise
        return wrapper
    return decorator

@handle_connection_errors("Azure")
def _get_azure_response(prompt: str, config: Dict, system_prompt: str) -> str:
    """Handle Azure OpenAI API requests"""
    import openai
    client = openai.AzureOpenAI(
        api_key=config['api_key'],
        api_version=config['api_version'],
        azure_endpoint=config['endpoint']
    )
    
    try:
        response = client.chat.completions.create(
            model=config['deployment_name'],
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            timeout=config.get('timeout', 30)
        )
        return response.choices[0].message.content.strip()
    except openai.APIError as e:
        print(f"♣ Azure API error: {str(e)}")
        raise

@handle_connection_errors("OpenAI")
def _get_openai_response(prompt: str, config: Dict, system_prompt: str) -> str:
    """Handle OpenAI direct API requests"""
    import openai
    client = openai.OpenAI(
        api_key=config['api_key'],
        organization=config.get('organization_id')
    )
    
    try:
        response = client.chat.completions.create(
            model=config['model'],
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            timeout=config.get('timeout', 30)
        )
        return response.choices[0].message.content.strip()
    except openai.APIError as e:
        print(f"♣ OpenAI API error: {str(e)}")
        raise

@handle_connection_errors("Anthropic")
def _get_anthropic_response(prompt: str, config: Dict) -> str:
    """Handle Anthropic API requests"""
    import anthropic
    client = anthropic.Anthropic(api_key=config['api_key'])
    
    try:
        response = client.messages.create(
            model=config['model'],
            max_tokens=1000,
            messages=[{
                "role": "user",
                "content": prompt
            }],
            timeout=config.get('timeout', 30)
        )
        return response.content[0].text
    except Exception as e:
        print(f"♣ Anthropic API error: {str(e)}")
        raise

def _extract_content_from_ollama(response) -> str:
    if hasattr(response, "message"):
        msg = response.message
        return getattr(msg, "content", None) or msg.get("content")

    if isinstance(response, dict):
        if "choices" in response:
            return response["choices"][0]["message"]["content"]
        if "message" in response:
            return response["message"]["content"]

    try:
        import json
        data = json.loads(str(response))
        return data["choices"][0]["message"]["content"]
    except Exception as exc:
        raise TypeError(
            f"Unable to extract content from Ollama response: {exc!r}"
        ) from exc

@handle_connection_errors("Ollama")
def _get_ollama_response(prompt: str, config: Dict) -> str:
    """
    Handle Ollama API requests.
    Supports both local Ollama (http://localhost:11434) and cloud Ollama.
    """
    try:
        # Try importing ollama package for local Ollama
        import ollama
        # Local Ollama using the ollama package
        response = ollama.chat(
            model=config['model'],
            messages=[{'role': 'user', 'content': prompt}]
        )
        return _extract_content_from_ollama(response)
    except ImportError:
        # Fallback to requests for cloud Ollama or when ollama package not installed
        import requests
        
        host = config.get('host', 'http://localhost:11434')
        model = config['model']
        api_key = config.get('api_key', '')
        timeout = config.get('timeout', 120)
        
        # Prepare headers
        headers = {'Content-Type': 'application/json'}
        if api_key:
            headers['Authorization'] = f'Bearer {api_key}'
        
        # Prepare request body
        data = {
            'model': model,
            'prompt': prompt,
            'stream': False
        }
        
        # Make API request
        response = requests.post(
            host,
            headers=headers,
            json=data,
            timeout=timeout
        )
        response.raise_for_status()
        
        # Extract response
        result = response.json()
        if 'response' in result:
            return result['response']
        elif 'message' in result and 'content' in result['message']:
            return result['message']['content']
        else:
            return str(result)
    
    except requests.exceptions.RequestException as e:
        print(f"♣ Ollama API error: {e}")
        raise

@handle_connection_errors("LiteLLM")
def _get_litellm_response(prompt: str, config: Dict, system_prompt: str) -> str:
    """Handle LiteLLM API requests"""
    import litellm
    if config.get('api_base'):
        litellm.api_base = config['api_base']
    
    try:
        response = litellm.completion(
            model=config['model'],
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            api_key=config['api_key'],
            timeout=config.get('timeout', 30)
        )
        if not response or not response.choices:
            raise ValueError("Invalid response from LiteLLM API - no choices returned")
            
        if not response.choices[0].message or not response.choices[0].message.content:
            raise ValueError("Invalid response format - missing message content")
            
        return response.choices[0].message.content.strip()
        
    except Exception as e:
        print(f"♣ LiteLLM API error: {str(e)}")
        raise

def get_ai_response(prompt: str, config: Dict, system_role: str = "code_fixer") -> str:
    """
    Get response from configured AI provider.
    
    Args:
        prompt (str): The prompt to send to the AI
        config (Dict): Configuration dictionary
        system_role (str): Role for system prompt - "code_fixer", "analyzer", or "report"
    
    Returns:
        str: The AI generated response
    """
    system_prompts = config.get('SYSTEM_PROMPTS', {
        "code_fixer": "You are a Python code fixing assistant. Provide only the corrected, shortest and optimized code without explanations and any comments at all.",
        "analyzer": "You are a Python error analysis assistant. Provide clear and concise explanation of the error and suggestions to fix it.", 
        "report": "You are a Python error reporting assistant. Provide a detailed report of the error, its cause, and the applied fix."
    })
    
    system_prompt = system_prompts.get(system_role, system_prompts["code_fixer"])
    
    try:
        provider = config.get('AI_PROVIDER', 'ollama').lower()
        if provider == 'azure':
            return _get_azure_response(prompt, config['AZURE'], system_prompt)
        elif provider == 'openai':
            return _get_openai_response(prompt, config['OPENAI'], system_prompt)
        elif provider == 'anthropic':
            return _get_anthropic_response(prompt, config['ANTHROPIC'])
        elif provider == 'ollama':
            # Ollama has no system message support in basic API — prepend it to the prompt
            full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
            return _get_ollama_response(full_prompt, config['OLLAMA'])
        elif provider == 'litellm':
            return _get_litellm_response(prompt, config['LITELLM'], system_prompt)
        else:
            raise ValueError(f"Unsupported AI provider: {provider}")
            
    except Exception as e:
        print(f"♣ Error getting AI response: {str(e)}")
        raise