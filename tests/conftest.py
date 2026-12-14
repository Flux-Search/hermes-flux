import os
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import agent.web_search_provider  # noqa: F401  Hermes is installed: test against the real base class.
except ImportError:
    module = types.ModuleType("agent.web_search_provider")

    class WebSearchProvider:
        pass

    module.WebSearchProvider = WebSearchProvider
    module.get_provider_env = lambda name: os.environ.get(name, "")
    sys.modules["agent"] = types.ModuleType("agent")
    sys.modules["agent.web_search_provider"] = module
