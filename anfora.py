"""Lo stile «Anfora» dei grafici: vernice nera, figure in argilla; le tre giare stanno in epoche.py. Lo stesso file sta in Pesetto e in Bilancia.

I grafici a tema escono dalle stesse funzioni degli originali: cambiano colori, caratteri e cornice, non i numeri.
"""
from pathlib import Path

from matplotlib import font_manager

NERO, ARGILLA, BIANCO, PORPORA, TENUE, RIGA, ASSE = "#1b130f", "#dc8f58", "#f8ead4", "#8c2f26", "#dcb28f", "#3a2a20", "#8a5a3a"
CHIARO = " · Chiaro"  # coda della didascalia degli originali: Pesetto ci accoppia i due grafici
for f in (Path(__file__).parent / "caratteri").glob("*.ttf"):
    font_manager.fontManager.addfont(f)

RC = {"font.family": ["Anfora", "DejaVu Sans"], "axes.edgecolor": ASSE, "axes.labelcolor": TENUE, "xtick.color": TENUE,
      "ytick.color": TENUE, "text.color": BIANCO, "savefig.facecolor": NERO, "hatch.color": ARGILLA, "hatch.linewidth": 1.4}
TITOLO = {"family": ["Anfora Titoli", "DejaVu Sans"], "fontweight": "normal"}


def titoli(nome):
    """Le due tendine su Notion, come in Granino."""
    return [f"{nome}, grafici dipinti", f"{nome}, grafici chiari"]


def tendine(nome, caricate):
    """caricate: [(id del file, didascalia)]. Una tendina per modo, solo se piena."""
    testo = lambda s: [{"type": "text", "text": {"content": s}}]
    fuori = []
    for titolo, chiaro in zip(titoli(nome), (False, True)):
        figli = [{"type": "image", "image": {"type": "file_upload", "file_upload": {"id": i}, "caption": testo(d)}}
                 for i, d in caricate if d.endswith(CHIARO) == chiaro]
        if figli:
            fuori.append({"type": "heading_3", "heading_3": {"rich_text": testo(titolo), "is_toggleable": True, "children": figli}})
    return fuori
