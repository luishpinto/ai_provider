"""Chiamata HTTP all'API DeepSeek (compatibile OpenAI)."""

from __future__ import annotations

import json as _json
from pathlib import Path
from typing import Any, Mapping

import requests

from .config import Config, get_config
from .errors import AIProviderError, APIResponseError
from .prompt import read_prompt, render

_last_usage: dict[str, Any] = {}


def get_last_usage() -> dict[str, Any]:
    """Token usati nell'ultima chiamata (dizionario vuoto se assenti)."""

    return dict(_last_usage)


def _endpoint(config: Config) -> str:
    base = config.base_url.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return f"{base}/chat/completions"


def _extract_error(response: requests.Response) -> str:
    """Estrae un messaggio leggibile dal corpo di errore dell'API."""

    try:
        data = response.json()
    except ValueError:
        data = None

    if isinstance(data, dict):
        error = data.get("error")
        if isinstance(error, dict) and error.get("message"):
            return str(error["message"])
        if isinstance(error, str):
            return error
        if data.get("message"):
            return str(data["message"])

    text = (response.text or "").strip()
    return text[:500] if text else f"HTTP {response.status_code}"


def _resolve_prompt(source: str | Path, values: Mapping[str, Any]) -> str:
    """Trasforma un prompt in testo, leggendo i file indicati con ``Path``."""

    if isinstance(source, Path):
        return read_prompt(source, **dict(values))
    if isinstance(source, str):
        return render(source, **dict(values)) if values else source
    raise AIProviderError(
        "Il prompt deve essere una stringa o un Path: "
        f"ricevuto {type(source).__name__}."
    )


def get_response(
    system: str | Path,
    user: str | Path,
    *,
    model: str | None = None,
    temperature: float = 0.7,
    max_tokens: int | None = None,
    json: bool = False,
    files: Mapping[str, Any] | None = None,
    timeout: float | None = None,
) -> str | dict[str, Any]:
    """Invia un prompt a DeepSeek e restituisce la risposta.

    Args:
        system: prompt di sistema; una stringa è testo, un ``Path`` viene
            letto come file.
        user: prompt utente; una stringa è testo, un ``Path`` viene letto
            come file. Può contenere placeholder ``{{ nome }}``.
        model: modello da usare (default dalla configurazione).
        temperature: creatività della risposta (0-2).
        max_tokens: limite massimo dei token generati.
        json: se True richiede una risposta JSON e restituisce un dict.
        files: valori per i placeholder di ``system`` e ``user``; i path
            esistenti vengono letti come file di dati.
        timeout: timeout della richiesta in secondi.

    Returns:
        Testo della risposta, oppure dict quando ``json=True``.
    """

    config = get_config()

    values = dict(files or {})
    system_text = _resolve_prompt(system, values)
    user_text = _resolve_prompt(user, values)

    payload: dict[str, Any] = {
        "model": model or config.model,
        "messages": [
            {"role": "system", "content": system_text},
            {"role": "user", "content": user_text},
        ],
        "temperature": temperature,
    }
    if max_tokens is not None:
        payload["max_tokens"] = int(max_tokens)
    if json:
        payload["response_format"] = {"type": "json_object"}

    effective_timeout = timeout if timeout is not None else config.timeout

    try:
        response = requests.post(
            _endpoint(config),
            headers={
                "Authorization": f"Bearer {config.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=effective_timeout,
        )
    except requests.Timeout as exc:
        raise AIProviderError(
            f"Timeout della richiesta a DeepSeek dopo {effective_timeout} secondi."
        ) from exc
    except requests.ConnectionError as exc:
        raise AIProviderError(
            "Impossibile connettersi a DeepSeek. Verifica la connessione di rete."
        ) from exc
    except requests.RequestException as exc:
        raise AIProviderError(
            f"Errore durante la richiesta a DeepSeek: {exc}"
        ) from exc

    if response.status_code >= 400:
        raise APIResponseError(
            f"DeepSeek ha risposto con HTTP {response.status_code}: "
            f"{_extract_error(response)}",
            status_code=response.status_code,
            response_body=response.text,
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise APIResponseError(
            "Risposta di DeepSeek non valida (JSON atteso).",
            status_code=response.status_code,
            response_body=response.text,
        ) from exc

    global _last_usage
    _last_usage = dict(data.get("usage") or {})

    choices = data.get("choices") or []
    if not choices:
        raise APIResponseError(
            "Risposta di DeepSeek senza campo 'choices'.",
            status_code=response.status_code,
            response_body=response.text,
        )

    message = choices[0].get("message") or {}
    content = message.get("content")
    content = "" if content is None else str(content).strip()

    if json:
        try:
            return _json.loads(content)
        except _json.JSONDecodeError as exc:
            raise AIProviderError(
                "La risposta non è JSON valido nonostante json=True. "
                f"Anteprima: {content[:300]!r}"
            ) from exc

    return content
