"""Calcoli sulle righe del Diario, senza Notion e senza disegni."""
from datetime import date

GRUPPI = ["Petto", "Schiena", "Gambe", "Spalle"]  # braccia, addome e cardio soli valgono "Altro"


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


def consigli(storia_, piano):
    """Tutte le serie al massimo dell'intervallo: più difficile. Due sedute senza superare la terz'ultima: fermo."""
    out = []
    attivi = {}
    for r in piano:
        if r["tipo"] == "Esercizio" and r.get("attivo", True):
            # lo stesso esercizio due volte nella giornata: le serie si sommano
            gia = attivi.setdefault((r["giornata"], r["nome"]), {**r, "serie": 0})
            gia["serie"] += r["serie"]
    for chiave, r in attivi.items():
        sedute = storia_.get(chiave)
        if not sedute:
            continue
        ordinate = [sedute[d] for d in sorted(sedute)]
        pesato = misura(sedute)[1]
        volume = [sum((kg if pesato else 1) * rip for kg, rip, _ in s) for s in ordinate]
        doppio = sum(n == r["nome"] for _, n in attivi) > 1
        nome = f"{r['nome']} ({r['giornata'].split(' · ')[-1].lower()})" if doppio else r["nome"]
        if r["max"] and sum(rip >= r["max"] for _, rip, _ in ordinate[-1]) >= r["serie"]:
            out.append(f"{nome}: rendi più difficile")
        elif len(volume) >= 3 and max(volume[-2:]) <= volume[-3]:
            out.append(f"{nome}: fermo")
    return out
