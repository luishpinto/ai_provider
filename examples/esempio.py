"""Esempio d'uso di ai_provider con un file CSV come dato.

Esecuzione (dalla radice del progetto, dopo aver creato il .env):

    python examples/esempio.py
"""

from pathlib import Path

import ai_provider

ROOT = Path(__file__).resolve().parent.parent
DATI = Path(__file__).resolve().parent / "dati.csv"

# 1) Connessione a DeepSeek: la chiave arriva dal file .env
ai_provider.init(env_file=ROOT / ".env")

# 2) Unisce il prompt utente al contenuto del file di dati
prompt = ai_provider.render(
    """
Analizza i dati di vendita qui sotto e indica:
1. il prodotto con il fatturato maggiore;
2. il mese con la crescita migliore;
3. due suggerimenti operativi.

INPUT:

{{ base_di_dati }}
""",
    base_di_dati=DATI,
)

print("--- PROMPT INVIATO ---")
print(prompt)

# 3) Ottiene la risposta
risposta = ai_provider.get_response(
    system="Sei un analista dati preciso. Rispondi in italiano, in modo sintetico.",
    user=prompt,
    temperature=0.2,
)

print("--- RISPOSTA ---")
print(risposta)

print("--- TOKEN USATI ---")
print(ai_provider.last_usage)
