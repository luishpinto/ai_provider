# AGENTS.md — contesto del progetto ai_provider

## Stato attuale (importante)

`ai_provider` è **solo** un'interfaccia Python per **DeepSeek**. La precedente
versione che integrava **Tavily** è stata eliminata: non reintrodurre Tavily,
ricerca web o altri provider in questo progetto. La ricerca Tavily vive nel
progetto separato `../ricerca_tavily`.

## Cosa fa

Libreria minimale per script Python:

- `init()` — carica `.env` e configura il client
- `get_response()` — chiamata HTTP a DeepSeek, con supporto JSON, prompt da `Path` e file di dati
- `render()` — sostituisce placeholder `{{ nome }}` (i path esistenti vengono letti)
- `read_prompt()` — legge un prompt da file o testo inline e compila i placeholder
- `load_file()` — legge file di testo; JSON/YAML vengono ri-serializzati in JSON
- `show_markdown()` — rendering Markdown in Colab/Jupyter
- `last_usage` — token dell'ultima chiamata

## Stack e struttura

- Python >= 3.10, unica dipendenza obbligatoria `requests`
- YAML opzionale (`pip install -e ".[yaml]"`)
- Codice in `ai_provider/`: `config.py`, `client.py`, `prompt.py`, `display.py`, `errors.py`
- Test offline in `tests/` (HTTP simulato, nessuna API key necessaria)
- Documentazione e messaggi in italiano

## Configurazione

Variabili in `.env`:

- `DEEPSEEK_API_KEY` (obbligatoria)
- `DEEPSEEK_MODEL` (default `deepseek-chat`)
- `DEEPSEEK_BASE_URL` (default `https://api.deepseek.com`)

Endpoint API compatibile OpenAI: `/chat/completions`.

## Comandi

```bash
pip install -e .
python3 -m unittest discover -s tests -v
```

Nota: su questa macchina `python` punta a Python 2.7, usare sempre `python3`.

## Convenzioni

- Niente nuove dipendenze senza necessità.
- La API key non deve mai finire in log, `repr` o file scritti dalla libreria.
- I test devono restare offline.
