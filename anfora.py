"""Lo stile «Anfora» dei grafici: vernice nera, figure in argilla, greca in testa. Lo stesso file sta in Pesetto e in Bilancia.

I grafici a tema escono dalle stesse funzioni degli originali: cambiano colori, caratteri e cornice, non i numeri.
"""
from pathlib import Path

import numpy as np
from matplotlib import font_manager
from matplotlib.path import Path as Traccia
from PIL import Image, ImageDraw

NERO, ARGILLA, BIANCO, PORPORA, TENUE, RIGA, ASSE = "#1b130f", "#dc8f58", "#f8ead4", "#8c2f26", "#dcb28f", "#3a2a20", "#8a5a3a"
CHIARO = " · Chiaro"  # coda della didascalia degli originali: Pesetto ci accoppia i due grafici
for f in (Path(__file__).parent / "caratteri").glob("*.ttf"):
    font_manager.fontManager.addfont(f)

RC = {"font.family": ["Anfora", "DejaVu Sans"], "axes.edgecolor": ASSE, "axes.labelcolor": TENUE, "xtick.color": TENUE,
      "ytick.color": TENUE, "text.color": BIANCO, "savefig.facecolor": NERO, "hatch.color": ARGILLA, "hatch.linewidth": 1.4}
TITOLO = {"family": ["Anfora Titoli", "DejaVu Sans"], "fontweight": "normal"}


def _curva(p0, p1, p2, p3, passi=8):
    t = np.linspace(0, 1, passi + 1)[1:, None]
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def anfora():
    """L'anfora come segno di matplotlib, alta 1 e centrata."""
    d = [np.array([(3.5, -22.0)]), np.array([(3.5, -20), (2.5, -18), (2.5, -15)])]
    a = [np.array(p, float) for p in ((2.5, -15), (8, -13), (9.5, -9), (8.5, -5), (7.5, 0), (4, 3), (2.5, 5))]
    d += [_curva(*a[:4]), _curva(*a[3:]), np.array([(2.5, 6), (4, 6), (4, 8)])]
    destra = np.vstack(d)
    p = np.vstack([destra, destra[::-1] * [-1, 1]]) * [1, -1]
    p = (p - [0, 7]) / 30
    return Traccia(np.vstack([p, p[:1]]), closed=True)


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


def incornicia(percorso):
    """Greca in testa e filetto d'argilla intorno; il disegno sotto non cambia di un punto."""
    dentro = Image.open(percorso).convert("RGB")
    w, h, lato, testa, u = dentro.width, dentro.height, 40, 118, 4.6
    foglio = Image.new("RGB", (w + 2 * lato, h + testa + lato), NERO)
    foglio.paste(dentro, (lato, testa))
    d = ImageDraw.Draw(foglio)
    d.rectangle([14, 14, foglio.width - 15, foglio.height - 15], outline=ARGILLA, width=5)
    d.rectangle([14, 14, foglio.width - 15, 104], fill=ARGILLA)
    quante = int((foglio.width - 60) / (20 * u))
    x0 = (foglio.width - quante * 20 * u) / 2
    for i in range(quante):
        for tratto in ([(1, 14), (1, 2), (16, 2), (16, 11), (6, 11), (6, 6.5), (11, 6.5)], [(0, 14), (21, 14)]):
            d.line([(x0 + (i * 20 + x) * u, 23 + y * u) for x, y in tratto], fill=NERO, width=10)
    foglio.save(percorso, optimize=True)
    return percorso
