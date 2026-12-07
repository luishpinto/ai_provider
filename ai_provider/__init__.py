"""ai_provider — accesso semplice a DeepSeek per i tuoi script Python.

Uso rapido::

    import ai_provider

    ai_provider.init()  # legge DEEPSEEK_API_KEY dal file .env

    prompt = ai_provider.render(
        "Analizza questi dati:\\n\\n{{ base_di_dati }}",
        base_di_dati="dati.csv",
    )

    risposta = ai_provider.get_response(
        system="Sei un analista dati preciso.",
        user=prompt,
    )
"""

from __future__ import annotations

from .client import get_last_usage, get_response
from .config import Config, get_config, init
from .display import show_markdown
from .errors import AIProviderError, APIResponseError, MissingAPIKeyError
from .prompt import load_file, read_prompt, render

__version__ = "0.1.0"

__all__ = [
    "init",
    "get_response",
    "render",
    "read_prompt",
    "load_file",
    "show_markdown",
    "get_config",
    "get_last_usage",
    "last_usage",
    "Config",
    "AIProviderError",
    "APIResponseError",
    "MissingAPIKeyError",
]


def __getattr__(name: str):
    """Rende ``ai_provider.last_usage`` sempre aggiornato."""

    if name == "last_usage":
        return get_last_usage()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
