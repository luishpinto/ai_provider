# ai_provider

Libreria Python minimalista per usare **DeepSeek** nei tuoi script: una sola import, il token in un file `.env`, una funzione per comporre il prompt con i dati e una per ottenere la risposta.

```python
import ai_provider
```

## Installazione

```bash
cd /home/beckter/python/projects/ai_provider
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Se usi il Python di sistema e pip è bloccato da PEP 668 (Debian/Ubuntu):

```bash
pip install --user -e .
# oppure, se sai cosa stai facendo:
pip install --break-system-packages -e .
```

L'unica dipendenza obbligatoria è `requests`. Il supporto YAML è opzionale:

```bash
pip install -e ".[yaml]"
```

## Configurazione

```bash
cp .env.example .env
```

Apri `.env` e inserisci la chiave presa da <https://platform.deepseek.com/api_keys>:

```dotenv
DEEPSEEK_API_KEY=sk-...
```

Variabili supportate:

| Variabile           | Default                     | Descrizione                          |
| ------------------- | --------------------------- | ------------------------------------ |
| `DEEPSEEK_API_KEY`  | —                           | Chiave API (obbligatoria)            |
| `DEEPSEEK_MODEL`    | `deepseek-chat`             | Modello (`deepseek-reasoner` è l'altro) |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com`  | Endpoint API                         |

Il file `.env` viene letto dalla cartella corrente oppure dal percorso passato a `init(env_file=...)`.

## Uso rapido

```python
import ai_provider

ai_provider.init()  # legge .env; si inizializza da solo anche se lo ometti

prompt = ai_provider.render(
    """
Analizza i dati:

INPUT:

{{ base_di_dati }}
""",
    base_di_dati="dati.csv",   # path esistente → contenuto del file
)

risposta = ai_provider.get_response(
    system="Sei un analista dati preciso.",
    user=prompt,
    temperature=0.2,
)
print(risposta)
```

### Scorciatoia con `files=`

Puoi saltare `render` e passare i dati direttamente a `get_response`:

```python
risposta = ai_provider.get_response(
    system="Sei un analista dati preciso.",
    user="Analizza questi dati:\n\nINPUT:\n{{ base_di_dati }}",
    files={"base_di_dati": "dati.csv"},
)
```

### Prompt da file

Puoi tenere i prompt in file separati, ad esempio `prompt/sys/scrittore_sys.md`
e `prompt/usr/riassumere_articolo_usr.md`:

```python
sys = ai_provider.read_prompt("prompt/sys/scrittore_sys.md")
usr = ai_provider.read_prompt(
    "prompt/usr/riassumere_articolo_usr.md",
    articolo="articoli/pezzo.md",
)

risposta = ai_provider.get_response(system=sys, user=usr)
```

`read_prompt` accetta sia un percorso (`str` o `Path`) sia direttamente il testo
del prompt. I path relativi vengono risolti dalla cartella corrente.

In alternativa puoi passare i file direttamente a `get_response` usando `Path`
per `system` e `user`:

```python
from pathlib import Path

risposta = ai_provider.get_response(
    system=Path("prompt/sys/scrittore_sys.md"),
    user=Path("prompt/usr/riassumere_articolo_usr.md"),
    files={"articolo": "articoli/pezzo.md"},
)
```

Le stringhe restano testo: `system="prompt/sys/scrittore_sys.md"` **non** viene
letto come file. Per i file usa `Path(...)` oppure `read_prompt(...)`.

### Risposta JSON

```python
dati = ai_provider.get_response(
    system="Rispondi sempre in JSON.",
    user='Estrai nome e città da: "Mario Rossi, Milano". Rispondi in JSON.',
    json=True,
)
print(dati["nome"], dati["citta"])
```

Con `json=True` la libreria chiede a DeepSeek il formato JSON e restituisce un `dict`. Il prompt deve contenere la parola "json" (requisito dell'API).

### Mostrare la risposta in Markdown (Colab/Jupyter)

```python
risposta = ai_provider.get_response(
    system="Rispondi con titoli, elenchi e tabelle.",
    user="Confronta i tre approcci principali.",
)
ai_provider.show_markdown(risposta)
```

In Colab/Jupyter il Markdown viene renderizzato; in un normale script Python il testo viene stampato.

## API

### `init(api_key=None, model=None, base_url=None, env_file=".env", *, timeout=None)`

Configura il client. Ordine di risoluzione della chiave: argomento → `DEEPSEEK_API_KEY` → configurazione precedente. È idempotente: puoi richiamarla per cambiare modello o endpoint. Se manca la chiave solleva `MissingAPIKeyError`.

### `get_response(system, user, *, model=None, temperature=0.7, max_tokens=None, json=False, files=None, timeout=None)`

Invia il prompt e restituisce il testo della risposta (o un `dict` con `json=True`). `system` e `user` accettano una stringa (testo) oppure un `Path` (file letto come prompt). `files` è una scorciatoia per riempire i placeholder sia di `system` sia di `user`; i valori che sono path esistenti vengono letti come file di dati. Su errori HTTP solleva `APIResponseError` (con `status_code` e `response_body`); su problemi di rete solleva `AIProviderError`.

### `render(template, **values)`

Sostituisce i placeholder `{{ nome }}` (con o senza spazi). Se un valore è un `Path` o una stringa che punta a un file esistente, inserisce il contenuto del file. Dizionari e liste vengono serializzati in JSON. Se un placeholder resta senza valore solleva `AIProviderError` con l'elenco dei nomi mancanti.

Puoi passare anche il template come `Path`, per leggerlo da file:

```python
prompt = ai_provider.render(Path("prompts/analisi.md"), base_di_dati="dati.csv")
```

### `read_prompt(source, **values)`

Legge un prompt da un file o da testo inline e compila i placeholder `{{ nome }}`.
`source` può essere:

- un `Path` (letto sempre come file);
- una stringa con il percorso di un file esistente;
- una stringa di testo normale, usata direttamente come prompt.

Il contenuto del file viene letto così com'è, senza conversioni JSON/YAML: un
prompt Markdown resta identico al file. Se una stringa sembra un percorso (per
esempio finisce con `.md`, `.txt` o `.prompt` e contiene un separatore) ma il
file non esiste, solleva `FileNotFoundError`.

### `load_file(path)`

Legge un file di dati e ne restituisce il testo. Supporta qualsiasi file di testo (`.txt`, `.md`, `.csv`, ...); `.json`, `.yaml` e `.yml` vengono interpretati e ri-serializzati in JSON indentato per essere più leggibili nel prompt.

### `show_markdown(text)`

Mostra il testo come Markdown in Colab/Jupyter; in un normale script Python lo stampa.

### `ai_provider.last_usage`

Dizionario con i token dell'ultima chiamata (`prompt_tokens`, `completion_tokens`, `total_tokens`, ...).

## Test

```bash
python -m unittest discover -s tests -v
```

I test sono offline: la chiamata HTTP a DeepSeek è simulata, quindi non serve la chiave API.

## Note

- `render` **non** è Jinja: supporta solo placeholder semplici `{{ nome }}`.
- I file di dati vengono inseriti integralmente nel prompt: controlla la dimensione rispetto al limite di contesto del modello.
- La chiave API non viene mai stampata da `repr(Config)` né salvata su disco dalla libreria.
- Per un uso multi-turno puoi concatenare le risposte al prompt utente, oppure estendere `client.py` con una funzione `chat(messages)`.

## Struttura

```
ai_provider/
├── ai_provider/
│   ├── __init__.py   # API pubblica
│   ├── config.py     # init + parser .env
│   ├── client.py     # chiamata HTTP DeepSeek
│   ├── display.py    # show_markdown per Colab/Jupyter
│   ├── prompt.py     # render + read_prompt + load_file
│   └── errors.py     # eccezioni
└── examples/
    ├── esempio.py
    ├── esempio_prompt_file.py
    ├── dati.csv
    └── prompt/
        ├── sys/analista_sys.md
        └── usr/analisi_usr.md
```
