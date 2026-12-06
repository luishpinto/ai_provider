"""Configurazione e caricamento del file .env.

La libreria non dipende da python-dotenv: il parser qui sotto gestisce
i casi comuni (commenti, virgolette, ``export``, valori vuoti).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from .errors import MissingAPIKeyError

DEFAULT_MODEL = "deepseek-chat"
DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_ENV_FILE = ".env"
DEFAULT_TIMEOUT = 120.0

_KEY_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


@dataclass
class Config:
    """Configurazione attiva del client DeepSeek."""

    api_key: str
    model: str = DEFAULT_MODEL
    base_url: str = DEFAULT_BASE_URL
    timeout: float = DEFAULT_TIMEOUT

    def __repr__(self) -> str:  # evita di stampare la chiave nei log
        return (
            f"Config(model={self.model!r}, "
            f"base_url={self.base_url!r}, "
            f"timeout={self.timeout!r})"
        )


_config: Config | None = None


def load_env_file(
    env_file: str | Path = DEFAULT_ENV_FILE,
    *,
    override: bool = False,
    required: bool = False,
) -> dict[str, str]:
    """Carica le variabili da un file .env.

    Args:
        env_file: percorso del file .env.
        override: se True sovrascrive le variabili già presenti in os.environ.
        required: se True solleva FileNotFoundError quando il file manca.

    Returns:
        Dizionario delle variabili lette dal file.
    """

    path = Path(env_file).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path

    if not path.is_file():
        if required:
            raise FileNotFoundError(f"File .env non trovato: {path}")
        return {}

    values: dict[str, str] = {}

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        if line.lower().startswith("export "):
            line = line[7:].lstrip()

        if "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        if not _KEY_RE.fullmatch(key):
            continue

        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            quote = value[0]
            value = value[1:-1]
            if quote == '"':
                value = (
                    value.replace("\\n", "\n")
                    .replace("\\t", "\t")
                    .replace('\\"', '"')
                )
        elif " #" in value:  # commento inline su valori non quotati
            value = value.split(" #", 1)[0].rstrip()

        values[key] = value
        if override or key not in os.environ:
            os.environ[key] = value

    return values


def init(
    api_key: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    env_file: str | Path | None = DEFAULT_ENV_FILE,
    *,
    timeout: float | None = None,
) -> Config:
    """Inizializza il client DeepSeek.

    Ordine di risoluzione della API key:
    argomento ``api_key`` → ``DEEPSEEK_API_KEY`` → configurazione precedente.

    Args:
        api_key: chiave esplicita (alternativa al file .env).
        model: modello DeepSeek (default ``deepseek-chat``).
        base_url: endpoint API (default ``https://api.deepseek.com``).
        env_file: file .env da caricare; ``None`` disabilita il caricamento.
            Se il percorso è diverso da ``.env`` deve esistere.
        timeout: timeout delle richieste in secondi (default 120).

    Raises:
        MissingAPIKeyError: se nessuna API key è disponibile.
        FileNotFoundError: se un ``env_file`` personalizzato non esiste.
    """

    global _config

    if env_file is not None:
        path = Path(env_file).expanduser()
        explicit = path.name != DEFAULT_ENV_FILE or path.parent != Path(".")
        load_env_file(path, required=explicit)

    previous = _config

    resolved_key = (
        api_key
        or os.getenv("DEEPSEEK_API_KEY")
        or (previous.api_key if previous else None)
    )
    if not resolved_key:
        raise MissingAPIKeyError(
            "API key DeepSeek non trovata. Aggiungi DEEPSEEK_API_KEY al file "
            ".env oppure chiama ai_provider.init(api_key='...')."
        )

    resolved_model = (
        model
        or os.getenv("DEEPSEEK_MODEL")
        or (previous.model if previous else DEFAULT_MODEL)
    )
    resolved_base_url = (
        base_url
        or os.getenv("DEEPSEEK_BASE_URL")
        or (previous.base_url if previous else DEFAULT_BASE_URL)
    )
    resolved_timeout = (
        timeout
        if timeout is not None
        else (previous.timeout if previous else DEFAULT_TIMEOUT)
    )

    _config = Config(
        api_key=resolved_key.strip(),
        model=resolved_model.strip(),
        base_url=resolved_base_url.rstrip("/"),
        timeout=float(resolved_timeout),
    )
    return _config


def get_config() -> Config:
    """Restituisce la configurazione attiva, inizializzandola se necessario."""

    if _config is None:
        return init()
    return _config


def reset() -> None:
    """Dimentica la configurazione attiva (utile nei test)."""

    global _config
    _config = None
