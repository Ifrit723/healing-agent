from .healing_agent import healing_agent

# Export the decorator directly
__all__ = ['healing_agent']

# Note: The module is kept as a normal module to allow submodule imports
# (e.g., from healing_agent.multi_strategy import RepairOrchestrator)
# The decorator can be used as: from healing_agent import healing_agent
