"""I grafici in PNG. Giornate ed esercizi vengono dal piano e dal Diario: nessun elenco fisso."""
from datetime import date, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

from dati import luogo, media_errore, misura  # noqa: E402

BG, TEXT, MUTED, GRID, AXIS = "#191919", "#efefef", "#9c9c9c", "#2b2b2b", "#3a3a3a"
BLUE, ORANGE, VERDE, ROSSO = "#338ced", "#e76624", "#00a888", "#e5484d"
MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": AXIS, "xtick.color": MUTED,
                     "ytick.color": MUTED, "text.color": TEXT, "savefig.facecolor": BG})
# Gli stessi colori delle opzioni "Routine" nel Diario ripetizioni di Notion.
COLORI = {"A · Spinta": "#e5484d", "B · Gambe quad": "#e76624", "C · Tirata": "#338ced", "D · Upper": "#9b6bdf",
          "E · Gambe post": "#00a888", "Palestra · Spinta": "#e255a1", "Palestra · Gambe": "#b98a68",
          "Palestra · Tirata": "#d9a520"}
# shortcut: la costanza mostra l'ultimo anno, oltre le etichette si toccano. Se serve di più, raggruppare per mese.
SETTIMANE = 53


def breve(giornata):
    return giornata.split(" · ")[-1]


def asse(ax, griglia="y"):
    ax.set_facecolor(BG)
    for lato in ("top", "right", "left"):
        ax.spines[lato].set_visible(False)
    ax.tick_params(labelsize=10, length=0, pad=6)
    ax.grid(axis=griglia, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    return ax


def figura(altezza, testo, sotto):
    fig = plt.figure(figsize=(12, altezza), dpi=200, facecolor=BG)
    fig.text(0.04, 1 - 0.40 / altezza, testo, fontsize=19, fontweight="bold", va="bottom")
    fig.text(0.04, 1 - 0.68 / altezza, sotto, fontsize=10.5, color=MUTED, va="bottom")
    return fig


def salva(fig, percorso):
    fig.savefig(percorso, dpi=200, facecolor=BG)
    plt.close(fig)
    return percorso


def panoramica(storia, dove, percorso):
    voci = {}
    for (giornata, nome), sedute in storia.items():
        if luogo(giornata) != dove:
            continue
        punti, pesato = misura(sedute)
        if len(punti) >= 8:
            prima, s_prima = media_errore([v for _, v in punti[:4]])
            ora, s_ora = media_errore([v for _, v in punti[-4:]])
            errore = 100 * ora / prima * ((s_ora / ora) ** 2 + (s_prima / prima) ** 2) ** 0.5
            # lo stesso esercizio in due giornate resta separato
            doppio = sum(n == nome for _, n in storia) > 1
            etichetta = f"{nome} ({breve(giornata).lower()})" if doppio else nome
            voci[etichetta] = (100 * (ora - prima) / prima, errore, prima, ora, "kg" if pesato else "rip.")
    if not voci:
        return None
    voci = sorted(voci.items(), key=lambda v: -v[1][0])
    h = 1.7 + 0.42 * len(voci)
    fig = figura(h, f"Variazione del massimale stimato {'in palestra' if dove == 'palestra' else 'a casa'}",
                 "Media delle ultime 4 sedute rispetto alle prime 4. Barre di errore: errore sulla media, propagato.")
    ax = asse(fig.add_axes([0.27, 0.45 / h, 0.53, 1 - 1.45 / h]), "x")
    ax.barh(range(len(voci)), [v[0] for _, v in voci], color=[VERDE if v[0] >= 0 else ROSSO for _, v in voci],
            height=0.62, xerr=[v[1] for _, v in voci],
            error_kw={"ecolor": TEXT, "elinewidth": 1.3, "capsize": 3, "capthick": 1.3})
    ax.set_yticks(range(len(voci)), [n for n, _ in voci])
    ax.invert_yaxis()
    ax.axvline(0, color=AXIS, lw=1)
    basso = min(0, min(v[0] - v[1] for _, v in voci) * 1.3)
    alto = max(v[0] + v[1] for _, v in voci) * 1.35
    ax.set_xlim(basso, max(alto, 5))
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f} %")
    for i, (_, (p, errore, prima, ora, unita)) in enumerate(voci):
        ax.annotate(f"{p:+.0f} ± {errore:.0f} %  (da {prima:.0f} a {ora:.0f} {unita})".replace("-", "−"),
                    (max(p + errore, 0), i), xytext=(7, 0), textcoords="offset points", va="center", fontsize=9.5,
                    fontweight="bold")
    return salva(fig, percorso)


def costanza(date_, percorso):
    lunedi = lambda g: g - timedelta(days=g.weekday())
    tutte = date_["palestra"] | date_["casa"]
    if not tutte:
        return None
    fine = lunedi(max(tutte))
    inizio = max(lunedi(min(tutte)), fine - timedelta(weeks=SETTIMANE - 1))
    settimane = [inizio + timedelta(weeks=i) for i in range((fine - inizio).days // 7 + 1)]
    a = [sum(lunedi(g) == s for g in date_["palestra"]) for s in settimane]
    b = [sum(lunedi(g) == s for g in date_["casa"]) for s in settimane]
    fig = figura(5.0, "Costanza", "Allenamenti per settimana. Il numero sotto ogni barra è il lunedì di quella settimana.")
    ax = asse(fig.add_axes([0.045, 0.17, 0.935, 0.6]))
    x = range(len(settimane))
    ax.bar(x, a, width=0.74, color=BLUE, label="Palestra", zorder=3)
    ax.bar(x, b, width=0.74, bottom=a, color=ORANGE, label="Casa", zorder=3)
    alto = max(i + j for i, j in zip(a, b))
    ax.set_xticks(x, [str(s.day) for s in settimane], fontsize=8)
    # Con poche settimane le barre restano strette invece di riempire la figura.
    ax.set_xlim(-0.6, max(len(settimane), 12) - 0.4)
    ax.set_ylim(0, alto + 0.4)
    ax.set_yticks(range(alto + 1))
    cambi = [i for i, s in enumerate(settimane) if i == 0 or s.month != settimane[i - 1].month] + [len(settimane)]
    for n, (da, al) in enumerate(zip(cambi, cambi[1:])):
        if n % 2:
            ax.axvspan(da - 0.5, al - 0.5, color="#222222", lw=0, zorder=0)
        ax.text((da + al - 1) / 2, -0.13, MESI[settimane[da].month - 1], transform=ax.get_xaxis_transform(),
                ha="center", va="top", fontsize=11, fontweight="bold", color=TEXT)
    ax.legend(frameon=False, labelcolor=MUTED, ncol=2, loc="lower right", bbox_to_anchor=(1, 1.02))
    return salva(fig, percorso)


def tinta(colore, quanto=0.11):
    """Il nero di fondo appena sfumato verso il colore."""
    misto = [round(int(BG[i:i + 2], 16) * (1 - quanto) + int(colore[i:i + 2], 16) * quanto) for i in (1, 3, 5)]
    return "#" + "".join(f"{v:02x}" for v in misto)


def pannelli(storia, piano, giornate, intestazione, linea, percorso):
    """Un riquadro per esercizio; titolo e sfondo col colore che la routine ha nel Diario."""
    voci = list(dict.fromkeys(
        (g, r["nome"]) for g in giornate for r in piano
        if r["giornata"] == g and r["tipo"] == "Esercizio" and r.get("attivo", True) and (g, r["nome"]) in storia))
    if not voci:
        return None
    tutte = [d for v in voci for d in storia[v]]
    primo, ultimo = min(tutte), max(tutte)
    margine = timedelta(days=max(3, (ultimo - primo).days // 12))
    n_righe = (len(voci) + 2) // 3
    cella, testata = 2.5, 0.95
    h = testata + cella * n_righe + 0.1
    fig = figura(h, intestazione, "Punti: singole sedute, massimale stimato in kg (ripetizioni a corpo libero). "
                 "Linea: media mensile, fascia: errore sulla media (s/√n).")
    for i, (g, nome) in enumerate(voci):
        colore = COLORI.get(g, MUTED)
        x0, y0 = 0.02 + (i % 3) * 0.322, 1 - (testata + cella * (i // 3 + 1)) / h
        fig.add_artist(FancyBboxPatch((x0 + 0.004, y0 + 0.07 / h), 0.308, (cella - 0.14) / h,
                                      boxstyle="round,pad=0,rounding_size=0.006", transform=fig.transFigure,
                                      facecolor=tinta(colore), edgecolor="none", zorder=-1))
        fig.text(x0 + 0.02, y0 + (cella - 0.42) / h, nome, color=colore, fontsize=12.5, fontweight="bold")
        ax = asse(fig.add_axes([x0 + 0.05, y0 + 0.42 / h, 0.245, (cella - 1.05) / h]))
        ax.patch.set_alpha(0)
        sedute = storia[(g, nome)]
        punti, pesato = misura(sedute)
        ax.scatter([d for d, _ in punti], [v for _, v in punti], s=60 if len(punti) == 1 else 22, color=linea,
                   alpha=1 if len(punti) < 3 else 0.45, lw=0)
        mesi = {}
        for d, v in punti:
            mesi.setdefault(d.year * 12 + d.month - 1, []).append(v)
        ms = range(min(mesi), max(mesi) + 1)
        x = [date(m // 12, m % 12 + 1, 15) for m in ms]
        stime = [media_errore(mesi[m]) if m in mesi else (float("nan"), float("nan")) for m in ms]
        if len(punti) > 1:
            ax.fill_between(x, [a - e for a, e in stime], [a + e for a, e in stime], color=linea, alpha=0.25, lw=0)
            ax.plot(x, [a for a, _ in stime], color=linea, lw=2.2, marker="o", ms=3)
        ax.set_xlim(primo - margine, ultimo + margine)
        if (ultimo - primo).days > 45:
            ax.xaxis.set_major_locator(mdates.MonthLocator(interval=max(1, (ultimo - primo).days // 120)))
            ax.xaxis.set_major_formatter(lambda v, _: MESI[mdates.num2date(v).month - 1])
        else:
            quando = sorted({d for d, _ in punti})
            ax.set_xticks(quando, [f"{d.day} {MESI[d.month - 1]}" for d in quando])
        ax.margins(y=0.3)
        ax.yaxis.set_major_locator(MaxNLocator(4, steps=[1, 2, 5, 10]))
        kg, rip = max((s[0], s[1]) for s in sedute[punti[-1][0]])
        ax.annotate(f"{kg:g} kg × {rip}" if pesato else f"{punti[-1][1]} rip.", punti[-1], xytext=(0, 9),
                    textcoords="offset points", ha="right" if len(punti) > 1 else "center", fontsize=9.5,
                    fontweight="bold")
    presenti = list(dict.fromkeys(g for g, _ in voci))
    if len(presenti) > 1:
        fig.legend(handles=[Patch(color=COLORI.get(g, MUTED), label=breve(g)) for g in presenti], frameon=False,
                   ncol=len(presenti), labelcolor=MUTED, loc="upper right", bbox_to_anchor=(0.98, 1 - 0.1 / h))
    return salva(fig, percorso)


def disegna(storia, piano, date_, cartella):
    cartella = Path(cartella)
    giornate = list(dict.fromkeys(r["giornata"] for r in piano if r["giornata"]))
    casa = [g for g in giornate if luogo(g) == "casa"]
    fatti = [panoramica(storia, dove, cartella / f"01_panoramica_{dove}.png") for dove in ("palestra", "casa")]
    fatti.append(costanza(date_, cartella / "02_costanza.png"))
    fatti.append(pannelli(storia, piano, [g for g in casa if "Gambe" not in g], "Upper a casa", ORANGE,
                          cartella / "03_casa_upper.png"))
    fatti.append(pannelli(storia, piano, [g for g in casa if "Gambe" in g], "Gambe a casa", ORANGE,
                          cartella / "04_casa_gambe.png"))
    for n, g in enumerate(g for g in giornate if luogo(g) == "palestra"):
        nome = breve(g)
        fatti.append(pannelli(storia, piano, [g], f"{nome} in palestra", BLUE,
                              cartella / f"{n + 5:02d}_palestra_{nome.lower()}.png"))
    return [p for p in fatti if p]
