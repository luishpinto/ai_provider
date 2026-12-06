"""Visualizzazione delle risposte in Markdown."""

from __future__ import annotations


def show_markdown(text: str) -> None:
    """Mostra il testo come Markdown in Colab/Jupyter; altrimenti lo stampa."""

    try:
        from IPython.display import Markdown, display
    except ImportError:
        print(text)
        return

    display(Markdown(text))
