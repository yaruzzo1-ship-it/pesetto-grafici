"""I grafici in PNG. Giornate ed esercizi vengono dal piano e dal Diario: nessun elenco fisso."""
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch  # noqa: E402
from matplotlib.patheffects import withStroke  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

import anfora  # noqa: E402
import epoche  # noqa: E402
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
# I due vestiti dello stesso grafico: `scala` ingrandisce le scritte, `titolo` è il carattere del titolo.
ORIGINALE = SimpleNamespace(tema=False, rc={}, scala=1, titolo={"fontweight": "bold"}, bg=BG, testo=TEXT, tenue=MUTED, griglia=GRID,
                            asse=AXIS, palestra=BLUE, casa=ORANGE, su=VERDE, giu=ROSSO, fascia="#222222")


def breve(giornata):
    return giornata.split(" · ")[-1]


def asse(ax, s, griglia="y"):
    ax.set_facecolor(s.bg)
    for lato in ("top", "right", "left"):
        ax.spines[lato].set_visible(False)
    ax.tick_params(labelsize=10 * s.scala, length=0, pad=6)
    ax.grid(axis=griglia, color=s.griglia, lw=0.8)
    ax.set_axisbelow(True)
    return ax


def figura(altezza, testo, sotto, s):
    fig = plt.figure(figsize=(12, altezza), dpi=200, facecolor=s.bg)
    fig.text(0.04, 1 - 0.40 / altezza, testo, fontsize=19 * s.scala, va="bottom", **s.titolo)
    fig.text(0.04, 1 - 0.68 / altezza, sotto, fontsize=10.5 * s.scala, color=s.tenue, va="bottom")
    return fig


def salva(fig, percorso, s):
    fig.savefig(percorso, dpi=200, facecolor=s.bg)
    plt.close(fig)
    return epoche.incornicia(percorso, s) if s.tema else percorso


def legenda_giare(fig, h, quali, altro=()):
    segni = [plt.Line2D([], [], ls="", marker=epoche.vaso(e, True), ms=25, color=e.colore, mew=0, label=n) for n, e in epoche.TUTTE if e in quali]
    fig.legend(handles=[*segni, *altro], frameon=False, ncol=5, labelcolor=epoche.ATTICA.testo, fontsize=14, handletextpad=0.3, columnspacing=1.4,
               loc="upper right", bbox_to_anchor=(0.985, 1 - 0.02 / h))


def panoramica(storia, dove, percorso, s=ORIGINALE):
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
            voci[etichetta] = (100 * (ora - prima) / prima, errore, prima, ora, "kg" if pesato else "rip.", epoche.di(giornata))
    if not voci:
        return None
    voci = sorted(voci.items(), key=lambda v: -v[1][0])
    h = 1.7 + 0.42 * len(voci)
    fig = figura(h, f"Variazione del massimale stimato {'in palestra' if dove == 'palestra' else 'a casa'}",
                 "Media delle ultime 4 sedute rispetto alle prime 4. Barre di errore: errore sulla media, propagato.", s)
    ax = asse(fig.add_axes([0.27, 0.45 / h, 0.53, 1 - 1.45 / h]), s, "x")
    barre = ax.barh(range(len(voci)), [v[0] for _, v in voci], color=[s.su if v[0] >= 0 else s.giu for _, v in voci],
                    height=0.62, xerr=[v[1] for _, v in voci],
                    error_kw={"ecolor": s.testo, "elinewidth": 1.3, "capsize": 3, "capthick": 1.3,
                              **({"path_effects": [withStroke(linewidth=4, foreground=s.bg)]} if s.tema else {})})
    for barra, (_, v) in zip(barre, voci):
        if s.tema:
            barra.set(facecolor=v[5].colore)
        if s.tema and v[0] < 0:  # chi scende: barra vuota a righe, non un altro colore
            barra.set(facecolor=s.bg, hatch="///", edgecolor=v[5].colore, hatchcolor=v[5].colore, linewidth=1.5)
    ax.set_yticks(range(len(voci)), [n for n, _ in voci])
    ax.invert_yaxis()
    if s.tema:  # la giara dice la giornata anche a chi non distingue i colori
        ax.tick_params(axis="y", pad=38)
        for i, (_, v) in enumerate(voci):
            ax.plot(-0.022, i, transform=ax.get_yaxis_transform(), marker=epoche.vaso(v[5], True), ms=23, color=v[5].colore, mew=0, clip_on=False)
        legenda_giare(fig, h, [e for _, e in epoche.TUTTE if any(v[5] is e for _, v in voci)])
    ax.axvline(0, color=s.asse, lw=1)
    basso = min(0, min(v[0] - v[1] for _, v in voci) * 1.3)
    alto = max(v[0] + v[1] for _, v in voci) * 1.35
    ax.set_xlim(basso, max(alto, 5))
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f} %")
    for i, (_, (p, errore, prima, ora, unita, _)) in enumerate(voci):
        ax.annotate(f"{p:+.0f} ± {errore:.0f} %  (da {prima:.0f} a {ora:.0f} {unita})".replace("-", "−"),
                    (max(p + errore, 0), i), xytext=(7, 0), textcoords="offset points", va="center", fontsize=9.5 * s.scala,
                    fontweight="bold")
    return salva(fig, percorso, s)


def costanza(date_, storia, percorso, s=ORIGINALE):
    lunedi = lambda g: g - timedelta(days=g.weekday())
    tutte = date_["palestra"] | date_["casa"]
    if not tutte:
        return None
    fine = lunedi(max(tutte))
    inizio = max(lunedi(min(tutte)), fine - timedelta(weeks=SETTIMANE - 1))
    settimane = [inizio + timedelta(weeks=i) for i in range((fine - inizio).days // 7 + 1)]
    a = [sum(lunedi(g) == w for g in date_["palestra"]) for w in settimane]
    b = [sum(lunedi(g) == w for g in date_["casa"]) for w in settimane]
    segno = "colonna" if s.tema else "barra"
    fig = figura(5.0, "Costanza", ("Una giara per allenamento." if s.tema else "Allenamenti per settimana.")
                 + f" Il numero sotto ogni {segno} è il lunedì di quella settimana.", s)
    ax = asse(fig.add_axes([0.045, 0.17, 0.935, 0.6]), s)
    x = range(len(settimane))
    alto = max(i + j for i, j in zip(a, b))
    if s.tema:
        grande = min(1050, (3 * 72 / (alto + 0.4) * 0.92) ** 2, (11.2 * 72 / max(len(settimane), 12) * 1.45) ** 2)
        fatte = {}  # (settimana, luogo) -> le epoche degli allenamenti, in ordine di data
        for (giornata, _), sedute in storia.items():
            for g in sedute:
                fatte.setdefault((lunedi(g), luogo(giornata)), {})[g, giornata] = epoche.di(giornata)
        pile = {}
        for i, w in enumerate(settimane):
            for dove, sotto, q in (("palestra", 0, a[i]), ("casa", a[i], b[i])):
                di_oggi = [e for _, e in sorted(fatte.get((w, dove), {}).items(), key=lambda v: v[0])]
                for k in range(q):
                    pile.setdefault((di_oggi[k].nome if k < len(di_oggi) else "attica", dove), []).append((i, sotto + k + 0.5))
        for (nome, dove), punti in pile.items():
            e = next(e for _, e in epoche.TUTTE if e.nome == nome)
            ax.scatter(*zip(*punti), s=grande, marker=epoche.vaso(e), zorder=3, linewidth=1.7,
                       facecolor=e.colore if dove == "palestra" else s.bg, edgecolor=e.colore)
        segno_luogo = lambda pieno, nome: plt.Line2D([], [], ls="", marker="s", ms=13, mfc=s.testo if pieno else s.bg, mec=s.testo, mew=1.7, label=nome)
        legenda_giare(fig, 5.0, [e for _, e in epoche.TUTTE if any(n == e.nome for n, _ in pile)], [segno_luogo(True, "Palestra, piena"), segno_luogo(False, "Casa, vuota")])
    else:
        ax.bar(x, a, width=0.74, color=s.palestra, label="Palestra", zorder=3)
        ax.bar(x, b, width=0.74, bottom=a, color=s.casa, label="Casa", zorder=3)
    ax.set_xticks(x, [str(w.day) for w in settimane], fontsize=8 * s.scala)
    # Con poche settimane le barre restano strette invece di riempire la figura.
    ax.set_xlim(-0.6, max(len(settimane), 12) - 0.4)
    ax.set_ylim(0, alto + 0.4)
    ax.set_yticks(range(alto + 1))
    cambi = [i for i, w in enumerate(settimane) if i == 0 or w.month != settimane[i - 1].month] + [len(settimane)]
    for n, (da, al) in enumerate(zip(cambi, cambi[1:])):
        if n % 2:
            ax.axvspan(da - 0.5, al - 0.5, color=s.fascia, lw=0, zorder=0)
        ax.text((da + al - 1) / 2, -0.13, MESI[settimane[da].month - 1], transform=ax.get_xaxis_transform(),
                ha="center", va="top", fontsize=11 * s.scala, fontweight="bold", color=s.testo)
    if not s.tema:
        ax.legend(frameon=False, labelcolor=s.tenue, ncol=2, loc="lower right", bbox_to_anchor=(1, 1.02))
    return salva(fig, percorso, s)


def segno(e, fondo):
    """Il punto sulla linea, uno per epoca: pieno come la figura nera, occhio come quello del polpo, chiaro come il cammeo."""
    return {"pieno": {"ms": 6.5, "mfc": e.colore, "mec": fondo, "mew": 1.4}, "occhio": {"ms": 6.5, "mfc": fondo, "mec": e.colore, "mew": 1.7},
            "cammeo": {"ms": 6.5, "mfc": e.testo, "mec": fondo, "mew": 1.4}}[e.punto]


def tinta(colore, quanto=0.11):
    """Il nero di fondo appena sfumato verso il colore."""
    misto = [round(int(BG[i:i + 2], 16) * (1 - quanto) + int(colore[i:i + 2], 16) * quanto) for i in (1, 3, 5)]
    return "#" + "".join(f"{v:02x}" for v in misto)


def pannelli(storia, piano, giornate, intestazione, linea, percorso, s=ORIGINALE):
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
                 "Linea: media mensile, fascia: errore sulla media (s/√n).", s)
    for i, (g, nome) in enumerate(voci):
        e = epoche.di(g)
        colore = s.testo if s.tema else COLORI.get(g, s.tenue)
        if s.tema:
            linea = e.colore
        x0, y0 = 0.02 + (i % 3) * 0.322, 1 - (testata + cella * (i // 3 + 1)) / h
        fig.add_artist(FancyBboxPatch((x0 + 0.004, y0 + 0.07 / h), 0.308, (cella - 0.14) / h,
                                      boxstyle="round,pad=0,rounding_size=0.006", transform=fig.transFigure,
                                      facecolor=s.fascia if s.tema else tinta(colore), edgecolor=s.asse if s.tema else "none",
                                      zorder=-1))
        fig.text(x0 + 0.02, y0 + (cella - 0.42) / h, nome, color=colore, fontsize=12.5 * (1.16 if s.tema else 1), fontweight="bold")
        if s.tema:  # la giara della giornata; se nel foglio ce ne sono più d'una, accanto c'è la lettera
            fig.add_artist(plt.Line2D([x0 + 0.293], [y0 + (cella - 0.33) / h], ls="", marker=epoche.vaso(e, True), ms=28, color=e.colore, mew=0))
            if len({v[0] for v in voci}) > 1:
                fig.text(x0 + 0.274, y0 + (cella - 0.42) / h, g.split(" · ")[0], color=e.colore, fontsize=15, ha="right", **s.titolo)
        ax = asse(fig.add_axes([x0 + 0.05, y0 + 0.42 / h, 0.245, (cella - 1.05) / h]), s)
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
            ax.plot(x, [a for a, _ in stime], color=linea, lw=2.6 if s.tema else 2.2, marker="o", **(segno(e, e.fascia if e is s else s.fascia) if s.tema else {"ms": 3}))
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
        sopra = max(v for d, v in punti if d > punti[-1][0] - timedelta(days=80)) if s.tema else punti[-1][1]  # non copre i punti vicini
        ax.annotate(f"{kg:g} kg × {rip}" if pesato else f"{punti[-1][1]} rip.", (punti[-1][0], sopra), xytext=(0, 14 if s.tema else 9),
                    textcoords="offset points", ha="right" if len(punti) > 1 else "center", fontsize=9.5 * s.scala,
                    fontweight="bold", **({"zorder": 6, "bbox": {"facecolor": s.fascia, "edgecolor": "none", "pad": 2}} if s.tema else {}))
    presenti = list(dict.fromkeys(g for g, _ in voci))
    if s.tema and len({epoche.di(g).nome for g in presenti}) > 1:
        legenda_giare(fig, h, [epoche.di(g) for g in presenti])
    elif not s.tema and len(presenti) > 1:
        fig.legend(handles=[Patch(color=COLORI.get(g, s.tenue), label=breve(g)) for g in presenti], frameon=False,
                   ncol=len(presenti), labelcolor=s.tenue, loc="upper right", bbox_to_anchor=(0.98, 1 - 0.1 / h))
    return salva(fig, percorso, s)


def disegna(storia, piano, date_, cartella):
    """[(percorso, didascalia)]: ogni grafico a tema e poi il suo originale, con la stessa didascalia più « · Chiaro»."""
    giornate = list(dict.fromkeys(r["giornata"] for r in piano if r["giornata"]))
    casa = [g for g in giornate if luogo(g) == "casa"]
    palestra = [g for g in giornate if luogo(g) == "palestra"]
    voci = [(f"01_panoramica_{dove}", f"Massimale stimato · {dove.capitalize()}", panoramica, (storia, dove)) for dove in ("palestra", "casa")]
    voci.append(("02_costanza", "Costanza", costanza, (date_, storia)))
    voci += [("03_casa_upper", "Upper · Casa", pannelli, (storia, piano, [g for g in casa if "Gambe" not in g], "Upper a casa", "casa")),
             ("04_casa_gambe", "Gambe · Casa", pannelli, (storia, piano, [g for g in casa if "Gambe" in g], "Gambe a casa", "casa"))]
    voci += [(f"{n:02d}_palestra_{breve(g).lower()}", f"{breve(g)} · Palestra", pannelli,
              (storia, piano, [g], f"{breve(g)} in palestra", "palestra")) for n, g in enumerate(palestra, 5)]
    fatti = []
    for file, didascalia, funzione, dati in voci:
        tema = epoche.di(dati[2][0]) if funzione is pannelli and dati[2] else epoche.ATTICA
        for s, coda, fine in ((tema, "", ""), (ORIGINALE, "_chiaro", anfora.CHIARO)):
            argomenti = (*dati[:-1], getattr(s, dati[-1])) if funzione is pannelli else dati
            with plt.rc_context(s.rc):
                percorso = funzione(*argomenti, Path(cartella) / f"{file}{coda}.png", s=s)
            if percorso:
                fatti.append((percorso, didascalia + fine))
    return fatti
