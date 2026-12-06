"""Eccezioni pubbliche della libreria ai_provider."""

from __future__ import annotations


class AIProviderError(Exception):
    """Errore generico della libreria ai_provider."""


class MissingAPIKeyError(AIProviderError):
    """API key DeepSeek non trovata."""


class APIResponseError(AIProviderError):
    """Risposta di errore restituita dall'API DeepSeek."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        response_body: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body
