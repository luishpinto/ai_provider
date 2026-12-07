"""Composizione dei prompt: placeholder ``{{ nome }}`` e lettura file dati."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .errors import AIProviderError

_PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
_STRUCTURED_SUFFIXES = {".json", ".yaml", ".yml"}
_PROMPT_SUFFIXES = {".md", ".txt", ".prompt"}
_MAX_INLINE_PATH = 4096


def _read_text(path: Path) -> str:
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def load_file(path: str | Path) -> str:
    """Legge un file di dati e ne restituisce il contenuto testuale.

    I file ``.json``, ``.yaml`` e ``.yml`` vengono interpretati e
    ri-serializzati in JSON indentato, cosi' il prompt resta leggibile.
    Gli altri formati di testo (``.txt``, ``.md``, ``.csv``, ...) vengono
    restituiti cosi' come sono.
    """

    file_path = Path(path).expanduser()
    if not file_path.is_file():
        raise FileNotFoundError(f"File dati non trovato: {file_path.resolve()}")

    text = _read_text(file_path)
    suffix = file_path.suffix.lower()

    if suffix == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise AIProviderError(
                f"Il file JSON non è valido: {file_path} "
                f"({exc.msg}, riga {exc.lineno})."
            ) from exc
        return json.dumps(data, ensure_ascii=False, indent=2)

    if suffix in {".yaml", ".yml"}:
        try:
            import yaml
        except ImportError:
            return text
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise AIProviderError(
                f"Il file YAML non è valido: {file_path} ({exc})."
            ) from exc
        return json.dumps(data, ensure_ascii=False, indent=2, default=str)

    return text


def _looks_like_path(value: str) -> bool:
    if not value or len(value) > _MAX_INLINE_PATH:
        return False
    return "\n" not in value and "\r" not in value


def _prompt_path_hint(value: str) -> bool:
    """Indica se una stringa sembra il path di un prompt e non testo inline."""

    if not _looks_like_path(value):
        return False
    if Path(value).suffix.lower() not in _PROMPT_SUFFIXES:
        return False
    return (
        value.startswith(("/", "./", "../", "~/", "~"))
        or "/" in value
        or "\\" in value
    )


def read_prompt(source: str | Path, **values: Any) -> str:
    """Legge un prompt da un file o da testo inline e compila i placeholder.

    Il contenuto del file viene letto cosi' com'e' (nessuna conversione
    JSON/YAML): i prompt Markdown restano identici al file.

    Args:
        source: ``Path`` di un file, stringa con il percorso di un file
            esistente, oppure testo del prompt.
        **values: valori da inserire nei placeholder ``{{ nome }}``.

    Raises:
        FileNotFoundError: se un percorso indica un file inesistente.
        AIProviderError: se il prompt contiene placeholder senza valore.
    """

    if isinstance(source, Path):
        path = source.expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"File prompt non trovato: {path.resolve()}")
        template = _read_text(path)
    elif isinstance(source, str):
        candidate = Path(source).expanduser()
        try:
            is_file = _looks_like_path(source) and candidate.is_file()
        except (OSError, ValueError):
            is_file = False

        if is_file:
            template = _read_text(candidate)
        elif _prompt_path_hint(source):
            raise FileNotFoundError(
                f"File prompt non trovato: {candidate.resolve()}"
            )
        else:
            template = source
    else:
        raise TypeError(
            "Il prompt deve essere una stringa o un path: "
            f"ricevuto {type(source).__name__}."
        )

    return render(template, **values)


def _coerce(value: Any) -> str:
    """Trasforma un valore in testo, leggendo i file quando serve."""

    if isinstance(value, Path):
        return load_file(value)

    if isinstance(value, str):
        if _looks_like_path(value):
            candidate = Path(value).expanduser()
            if candidate.is_file():
                return load_file(candidate)
        return value

    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False, indent=2, default=str)

    return str(value)


def render(template: str | Path, **values: Any) -> str:
    """Riempie i placeholder ``{{ nome }}`` di un prompt.

    Un valore che è un ``Path`` o una stringa che punta a un file esistente
    viene sostituito con il contenuto del file. Dizionari e liste vengono
    serializzati in JSON.

    Args:
        template: testo del prompt, oppure ``Path`` di un file da leggere.
        **values: valori da inserire nei placeholder.

    Raises:
        AIProviderError: se il prompt contiene placeholder senza valore.
        FileNotFoundError: se un file indicato non esiste.
    """

    if isinstance(template, Path):
        template_text = load_file(template)
    else:
        template_text = str(template)

    missing: set[str] = set()

    def substitute(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in values:
            missing.add(name)
            return match.group(0)
        return _coerce(values[name])

    rendered = _PLACEHOLDER_RE.sub(substitute, template_text)

    if missing:
        elenco = ", ".join(sorted(missing))
        raise AIProviderError(
            f"Placeholder senza valore nel prompt: {elenco}. "
            "Passa i valori come argomenti: render(testo, nome=valore)."
        )

    return rendered
