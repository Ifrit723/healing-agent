# Healing Agent Configuration File
# -------------------------------
# This file contains all configuration options for the Healing Agent library.
# You can customize the AI provider, model settings, and other behaviors.

# AI Provider Configuration
# -----------------------
# Supported providers: 'azure', 'openai', 'ollama', 'litellm', 'anthropic'
import os

HEALING_AGENT_CONFIG_VERSION = "0.2.6"  
AI_PROVIDER = "ollama"  

# Azure OpenAI Configuration
# ------------------------
AZURE = {
    "api_key": os.getenv("AZURE_OPENAI_API_KEY", "XXX"),
    "endpoint": os.getenv("AZURE_OPENAI_ENDPOINT", "https://XXX.openai.azure.com"),
    "deployment_name": os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o-mini"),
    "api_version": "2024-02-01"
}

# OpenAI Direct Configuration  
# -------------------------
OPENAI = {
    "api_key": os.getenv("OPENAI_API_KEY", ""),
    "model": os.getenv("OPENAI_MODEL", "gpt-5-nano"),
}

# Anthropic Configuration
# ---------------------
ANTHROPIC = {
    "api_key": os.getenv("ANTHROPIC_API_KEY", "your-anthropic-key-here"),
    "model": os.getenv("ANTHROPIC_MODEL", "claude-2")  # or claude-instant-1
}

# Ollama Configuration
# ------------------
OLLAMA = {
    "host": os.getenv("OLLAMA_HOST", "https://ollama.com/api/generate"),
    "model": os.getenv("OLLAMA_MODEL", "gpt-oss:120b-cloud"),
    "api_key": os.getenv("OLLAMA_API_KEY", ""),
    "timeout": int(os.getenv("OLLAMA_TIMEOUT", "120"))
}

# LiteLLM Configuration
# -------------------
LITELLM = {
    "api_key": os.getenv("LITELLM_API_KEY", "your-litellm-key"),  # If using hosted LiteLLM
    "model": os.getenv("LITELLM_MODEL", "gpt-4"),  # Model identifier
    "api_base": os.getenv("LITELLM_API_BASE", None)  # Optional custom API base URL
}

# Healing Agent Behavior Configuration
# ---------------------------------
MAX_ATTEMPTS = 3  # Maximum number of fix attempts
DEBUG = True  # Enable detailed logging
AUTO_FIX = True  # Automatically apply fixes without confirmation
AUTO_SYSCHANGE = False  # Automatically apply system changes without confirmation

# Healing Agent System Prompts
# ---------------------------
SYSTEM_PROMPTS = {
    "code_fixer": "You are a Python code fixing assistant. Provide only the corrected code without explanations.",
    "analyzer": "You are a Python error analysis assistant. Provide clear and concise explanation of the error and suggestions to fix it.",
    "report": "You are a Python error reporting assistant. Provide a detailed report of the error, its cause, and the applied fix."
}

# Backup and Storage Configuration
# -----------------------------
BACKUP_ENABLED = True  # Enable code backups before fixes
SAVE_EXCEPTIONS = True  # Save exception contexts for analysis
SAVE_AI_FIXES = True  # New parameter to control saving AI code suggestions


# Multi-Strategy Repair Configuration
# ---------------------------------
# Enable multi-strategy repair for higher quality fixes at the cost of increased computation time
MULTI_STRATEGY_ENABLED = True  # Disabled by default for backward compatibility

MULTI_STRATEGY_CONFIG = {
    # Number of candidate patches to generate in parallel
    "num_candidates": 3,
    
    # Timeout for all candidate generation (seconds)
    "generation_timeout": 60.0,
    
    # Timeout per candidate execution (seconds)
    "execution_timeout": 5.0,  # Reduced from 10.0 to speed up process
    
    # Scoring weights for candidate evaluation (must sum to any positive value, will be normalized)
    # NEW 4-LAYER SYSTEM:
    "scoring_weights": {
        "semantic_syntactic": 0.3,   # Weight for semantic/syntactic correctness (NEW)
        "complexity": 0.3,            # Weight for complexity analysis (INCREASED from 0.1)
        "logic_interpretation": 0.3,  # Weight for AI logic interpretation (NEW)
        "test_passage": 0.1           # Weight for test pass rate (REDUCED from 0.4)
    },
    
    # Tie-breaking criterion when candidates have equal scores
    # Options: "similarity", "complexity", "generation_order"
    "tie_breaker": "similarity",
    
    # Score reduction per unit increase in cyclomatic complexity
    "complexity_penalty_rate": 0.1,
    
    # Strategy definitions for candidate generation
    "strategies": {
        "conservative": {
            "temperature": 0.2,
            "prompt_suffix": "Make minimal changes to fix the error. Preserve the original code structure as much as possible."
        },
        "creative": {
            "temperature": 0.9,
            "prompt_suffix": "Consider alternative approaches to solve this error. Think creatively about different solutions."
        },
        "focused": {
            "temperature": 0.5,
            "prompt_suffix": "Focus on the specific error context provided. Analyze the error carefully and provide a targeted fix."
        }
    }
}

# Enhanced Interactive Dashboard Configuration
# -------------------------------------------
# Configuration for the new interactive dashboard with 4-layer analysis
DASHBOARD_CONFIG = {
    # Enable/disable dashboard generation
    "enabled": True,
    
    # Automatically open dashboard in browser after generation
    "auto_open": True,
    
    # Dashboard output directory (relative to project root)
    "output_dir": "_healing_agent_dashboards",
    
    # Theme: "light" or "dark"
    "theme": "light",
    
    # Enable draggable panels
    "draggable_panels": True,
    
    # Enable rethink feature
    "enable_rethink": True,
    
    # Maximum rethink attempts per session
    "max_rethink_attempts": 3,
    
    # Complexity analysis input sizes
    "complexity_input_sizes": [10, 100, 1000, 10000],
    
    # Algorithm max steps
    "algorithm_max_steps": 10
}
