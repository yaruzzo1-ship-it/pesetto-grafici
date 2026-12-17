"""Calcoli sulle righe del Diario, senza Notion e senza disegni."""
import math
from datetime import date

GRUPPI = ["Petto", "Schiena", "Gambe", "Spalle"]  # braccia, addome e cardio soli valgono "Altro"

# Il giochino: per arrivare al livello n servono XP_LIVELLO × n² XP (1 XP = 1 kg di massimale stimato).
# Con 10, un gruppo di 5 esercizi tra 40 e 100 kg sta tra il livello 4 e il 7. Il livello totale somma i 4 gruppi,
# quindi la sua soglia è 4 volte tanto: chi ha i gruppi tutti a 6 ha livello totale 6.
XP_LIVELLO = 10
TITOLI = [(0, "Principiante"), (3, "Allievo"), (6, "Atleta"), (9, "Veterano"), (12, "Campione"), (15, "Leggenda")]


def _righe(diario):
    """(data, giornata, esercizio, ripetizioni, kg, nota). Le righe senza data, routine o esercizio si saltano."""
    for pagina in diario:
        p = pagina["properties"]
        data = (p.get("Data") or {}).get("date")
        giornata = (p.get("Routine") or {}).get("select")
        nome = (p.get("Esercizio") or {}).get("select")
        if not (data and giornata and nome):
            continue
        rip = [(p.get(f"Serie {i}") or {}).get("number") for i in range(1, 5)]
        nota = "".join(t["plain_text"] for t in (p.get("Note") or {}).get("rich_text", []))
        yield (date.fromisoformat(data["start"][:10]), giornata["name"], nome["name"],
               [int(r) for r in rip if r is not None], float((p.get("Peso kg") or {}).get("number") or 0), nota)


def luogo(giornata):
    return "palestra" if giornata.startswith("Palestra") else "casa"


def storia(diario):
    """(giornata, esercizio) -> {data: [(kg, ripetizioni, nota)]}"""
    out = {}
    for data, giornata, nome, rip, kg, nota in _righe(diario):
        if rip:
            out.setdefault((giornata, nome), {}).setdefault(data, []).extend((kg, r, nota) for r in rip)
    return out


def misura(sedute):
    """Per seduta: massimale stimato (Epley) della serie migliore; a corpo libero, ripetizioni totali."""
    pesato = any(kg > 0 for serie in sedute.values() for kg, *_ in serie)
    punti = []
    for g, serie in sorted(sedute.items()):
        if pesato:
            buone = [kg * (1 + rip / 30) for kg, rip, _ in serie if kg > 0]
            if buone:
                punti.append((g, max(buone)))
        else:
            punti.append((g, sum(rip for _, rip, _ in serie)))
    return punti, pesato


def media_errore(valori):
    """Media ed errore sulla media s/√n (s campionaria, n-1). Con n=1 niente errore."""
    n = len(valori)
    media = sum(valori) / n
    if n < 2:
        return media, float("nan")
    return media, (sum((v - media) ** 2 for v in valori) / (n - 1) / n) ** 0.5


def giorni(diario, muscoli):
    """data -> gruppi allenati (dal più al meno), principale, luogo, numero di serie."""
    conti = {}
    for data, giornata, nome, rip, *_ in _righe(diario):
        g = conti.setdefault(data, {"gruppi": {}, "luoghi": {"casa": 0, "palestra": 0}})
        g["luoghi"][luogo(giornata)] += len(rip)
        gruppo = muscoli.get(nome)
        if gruppo in GRUPPI and rip:
            g["gruppi"][gruppo] = g["gruppi"].get(gruppo, 0) + len(rip)
    out = {}
    for data, g in conti.items():
        ordine = sorted(g["gruppi"], key=lambda m: (-g["gruppi"][m], GRUPPI.index(m))) or ["Altro"]
        palestra = g["luoghi"]["palestra"] > g["luoghi"]["casa"]
        out[data] = {"muscoli": ordine, "principale": ordine[0], "luogo": "In palestra" if palestra else "A casa",
                     "serie": sum(g["luoghi"].values())}
    return out


def date_per_luogo(diario):
    out = {"casa": set(), "palestra": set()}
    for data, giornata, *_ in _righe(diario):
        out[luogo(giornata)].add(data)
    return out


def ultime_date(storia_):
    out = {}
    for (giornata, _), sedute in storia_.items():
        out[giornata] = max(max(sedute), out.get(giornata, date.min))
    return out


def livello(xp, passo=XP_LIVELLO):
    """Livello n = floor(√(xp/passo)): {livello, progresso verso il prossimo (0-1), xp, xp_prossimo, mancano}."""
    n = int(math.sqrt(max(xp, 0) / passo))
    soglia = passo * (n + 1) ** 2
    return {"livello": n, "progresso": round((xp - passo * n * n) / (soglia - passo * n * n), 4),
            "xp": math.floor(xp), "xp_prossimo": soglia, "mancano": soglia - math.floor(xp)}


def gioco(storia_, muscoli, aggiornato):
    """Livello per gruppo muscolare: XP = somma dei massimali stimati migliori di sempre dei suoi esercizi.
    A corpo libero la serie migliore conta come tanti kg quante le ripetizioni: poco, ma qualcosa."""
    migliore = {}
    for (_, nome), sedute in storia_.items():
        punti, pesato = misura(sedute)
        if pesato:
            valore = max((v for _, v in punti), default=0)
        else:
            valore = max(rip for serie in sedute.values() for _, rip, _ in serie)
        migliore[nome] = max(valore, migliore.get(nome, 0))  # stesso esercizio in più giornate: vale il migliore
    xp = {g: 0.0 for g in GRUPPI}
    for nome, valore in migliore.items():
        if muscoli.get(nome) in xp:
            xp[muscoli[nome]] += valore
    totale = livello(sum(xp.values()), XP_LIVELLO * len(GRUPPI))
    return {**totale, "titolo": [t for n, t in TITOLI if totale["livello"] >= n][-1],
            "gruppi": {g: livello(v) for g, v in xp.items()}, "aggiornato": aggiornato}
