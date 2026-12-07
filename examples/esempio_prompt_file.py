"""Esempio d'uso di ai_provider con prompt letti da file.

Esecuzione (dalla radice del progetto, dopo aver creato il .env):

    python examples/esempio_prompt_file.py
"""

from pathlib import Path

import ai_provider

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_DIR = Path(__file__).resolve().parent
PROMPT_DIR = EXAMPLE_DIR / "prompt"
DATI = EXAMPLE_DIR / "dati.csv"

# 1) Connessione a DeepSeek: la chiave arriva dal file .env
ai_provider.init(env_file=ROOT / ".env")

# 2) Legge i prompt da file e riempie i placeholder con i dati
system = ai_provider.read_prompt(PROMPT_DIR / "sys" / "analista_sys.md")
prompt = ai_provider.read_prompt(
    PROMPT_DIR / "usr" / "analisi_usr.md",
    base_di_dati=DATI,
)

print("--- PROMPT INVIATO ---")
print(prompt)

# 3) Ottiene la risposta. In alternativa, get_response accetta direttamente
#    i Path dei prompt senza passare da read_prompt:
#
#    risposta = ai_provider.get_response(
#        system=PROMPT_DIR / "sys" / "analista_sys.md",
#        user=PROMPT_DIR / "usr" / "analisi_usr.md",
#        files={"base_di_dati": DATI},
#        temperature=0.2,
#    )
risposta = ai_provider.get_response(
    system=system,
    user=prompt,
    temperature=0.2,
)

print("--- RISPOSTA ---")
print(risposta)

print("--- TOKEN USATI ---")
print(ai_provider.last_usage)
