"""Le tre epoche dei grafici: colori, sagome e fregi delle giare dell'app. Spinta attica, Tirata micenea, Gambe vetro romano.

I fregi e le sagome escono dai pennelli di vasi.js (fregi.html e crea.py): cambiano colori e cornice, non i numeri.
"""
import json
import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from matplotlib.path import Path as Traccia
from PIL import Image, ImageDraw

import anfora

QUI = Path(__file__).parent
SAGOME = json.loads((QUI / "fregi/sagome.json").read_text("utf8")) if (QUI / "fregi/sagome.json").exists() else {}


def _epoca(nome, bg, fascia, griglia, asse, tenue, colore, filo, punto, testo="#f8ead4"):
    return SimpleNamespace(nome=nome, tema=True, scala=1.3, titolo=anfora.TITOLO, bg=bg, fascia=fascia, griglia=griglia, asse=asse,
                           tenue=tenue, testo=testo, colore=colore, su=colore, giu=bg, palestra=colore, casa=colore, filo=filo, punto=punto,
                           rc={**anfora.RC, "axes.edgecolor": asse, "axes.labelcolor": tenue, "xtick.color": tenue, "ytick.color": tenue,
                               "text.color": testo, "savefig.facecolor": bg, "hatch.color": colore})


# I tre colori stanno insieme nello stesso grafico: distanza minima 18,8 per chi non distingue rosso e verde. La sabbia dell'app era troppo vicina all'argilla.
ATTICA = _epoca("attica", "#1b130f", "#281c16", "#3a2a20", "#8a5a3a", "#dcb28f", "#dc7f43", "#c9733a", "pieno")
MICENE = _epoca("micene", "#17110c", "#261b13", "#392b1c", "#87643f", "#dcc09a", "#ecd3a3", "#cfab74", "occhio")
ROMA = _epoca("roma", "#0b0f1f", "#151c38", "#232c50", "#50629f", "#bcc7ea", "#7f97ea", "#e6ddcb", "cammeo", "#f3ecdd")
TUTTE = (("Spinta", ATTICA), ("Tirata", MICENE), ("Gambe", ROMA))


def di(giornata):
    """Come Atleta.mossa nell'app: quello che non è gambe né tirata è spinta."""
    return ROMA if re.search("gamb|leg", giornata, re.I) else MICENE if re.search("tira|pull", giornata, re.I) else ATTICA


def vaso(epoca, manici=False):
    """La sagoma della giara come segno di matplotlib, alta 1 e centrata."""
    pezzi = [np.array(p, float) * [1, -1] for p in SAGOME[epoca.nome][:None if manici else 1]]
    codici = [c for p in pezzi for c in [Traccia.MOVETO] + [Traccia.LINETO] * (len(p) - 2) + [Traccia.CLOSEPOLY]]
    return Traccia(np.vstack(pezzi), codici)


def incornicia(percorso, epoca):
    """Il fregio della giara in testa e al piede, un filo ai lati; il disegno dentro non cambia di un punto."""
    dentro = Image.open(percorso).convert("RGB")
    testa, piede = (Image.open(QUI / f"fregi/{epoca.nome}-{p}.png") for p in ("testa", "piede"))
    lato = (testa.width - dentro.width) // 2
    foglio = Image.new("RGB", (testa.width, dentro.height + testa.height + piede.height + 40), epoca.bg)
    foglio.paste(dentro, (lato, testa.height + 32))
    d = ImageDraw.Draw(foglio)
    d.rectangle([0, testa.height, foglio.width - 1, foglio.height - piede.height], outline=epoca.filo, width=6)
    foglio.paste(testa, (0, 0))
    foglio.paste(piede, (0, foglio.height - piede.height))
    foglio.save(percorso)
    return percorso
