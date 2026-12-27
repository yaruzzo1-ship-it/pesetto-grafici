"""Lettura e scrittura su Notion, come in soldi: 429, ritmo, «prima il nuovo, poi via il vecchio»."""
import json
import time
from datetime import date, datetime
from zoneinfo import ZoneInfo

from anfora import tendine, titoli

API = "https://api.notion.com/v1"
VERSION = "2022-06-28"

DB_DIARIO = "42f625121aa18192b3a1c63d0aa42074"
DB_PIANO = "436625121aa181989009f4f796c47e98"
DB_GIORNATE = "436625121aa18136a401def575387bc0"
DB_ROUTINE = "429625121aa181848030ce1779c036b3"
PAGINA_GRAFICI = "436625121aa181339fffd3d1c8534c2c"  # "Grafici allenamento", accanto al Diario

AGGIORNATI = "Aggiornati il"
SEZIONE = "🏺 Allenamento"  # le tendine: «…, grafici dipinti» e «…, grafici chiari»
ICONE = {"Petto": "🟦", "Schiena": "🟩", "Gambe": "🟧", "Spalle": "🟪", "Altro": "⬜"}


def _txt(s):
    return [{"type": "text", "text": {"content": s[:2000]}}]


def _plain(parti):
    return "".join(t.get("plain_text", "") for t in parti or [])


def _scelta(prop):
    return ((prop or {}).get("select") or {}).get("name") or ""


def _data(prop):
    d = (prop or {}).get("date")
    return date.fromisoformat(d["start"][:10]) if d else None


class Notion:
    def __init__(self, token, sessione=None, passo=0.34):
        if sessione is None:
            import requests  # solo qui: i test girano senza

            sessione = requests.Session()
            sessione.headers.update({"Authorization": f"Bearer {token}", "Notion-Version": VERSION})
        self.s, self.passo, self._ultima = sessione, passo, 0.0

    def _req(self, metodo, percorso, **kw):
        for _ in range(6):
            time.sleep(max(0.0, self._ultima + self.passo - time.monotonic()))  # al massimo 3 al secondo
            self._ultima = time.monotonic()
            r = self.s.request(metodo, API + percorso, timeout=60, **kw)
            if r.status_code != 429:
                break
            time.sleep(float(r.headers.get("Retry-After", 2)))
        if r.status_code >= 400:
            raise RuntimeError(f"Notion {metodo} {percorso} -> HTTP {r.status_code}: {r.text[:200]}")
        return r.json() if r.content else {}

    def righe(self, database, **corpo):
        out, cursore = [], None
        while True:
            body = {**corpo, "page_size": 100, **({"start_cursor": cursore} if cursore else {})}
            j = self._req("POST", f"/databases/{database}/query", json=body)
            out += j.get("results", [])
            if not j.get("has_more"):
                return out
            cursore = j["next_cursor"]

    def piano(self):
        """Tutte le righe, anche quelle non attive: servono per il gruppo muscolare dello storico."""
        ordine = [{"property": "Giornata", "direction": "ascending"}, {"property": "Ordine", "direction": "ascending"}]
        out = []
        for pagina in self.righe(DB_PIANO, sorts=ordine):
            p = pagina["properties"]
            out.append({"tipo": _scelta(p.get("Tipo")), "giornata": _scelta(p.get("Giornata")),
                        "nome": _plain((p.get("Esercizio") or {}).get("title")), "muscolo": _scelta(p.get("Muscolo")),
                        "serie": (p.get("Serie") or {}).get("number") or 0,
                        "max": (p.get("Rip max") or {}).get("number"),
                        "attivo": bool((p.get("Attivo") or {}).get("checkbox"))})
        return out

    # ---------------------------------------------------------------- grafici
    def _figli(self, blocco):
        out, cursore = [], None
        while True:
            q = {"page_size": 100, **({"start_cursor": cursore} if cursore else {})}
            j = self._req("GET", f"/blocks/{blocco}/children", params=q)
            out += j.get("results", [])
            if not j.get("has_more"):
                return out
            cursore = j["next_cursor"]

    def _carica(self, percorso):
        f = self._req("POST", "/file_uploads", json={"filename": percorso.name, "content_type": "image/png"})
        self._req("POST", f"/file_uploads/{f['id']}/send",
                  files={"file": (percorso.name, percorso.read_bytes(), "image/png")})
        return f["id"]

    def pubblica(self, pagina, immagini, gioco=None):
        """Rifà data, immagini e livello (blocco JSON letto dall'app) della pagina dei grafici. Quello che scrivi tu lì resta.

        immagini: [(percorso, didascalia)]; due tendine come in Granino, dipinti e chiari (didascalia con « · Chiaro»)."""
        caricate = [(self._carica(p), d) for p, d in immagini]  # se fallisce, restano i vecchi
        adesso = datetime.now(ZoneInfo("Europe/Rome")).strftime("%d/%m/%Y %H:%M")
        testo = f"{AGGIORNATI} {adesso}"
        if gioco:
            gruppi = " · ".join(f"{g} {x['livello']}" for g, x in gioco["gruppi"].items())
            testo = f"Livello {gioco['livello']}, {gioco['xp']} XP · {gruppi}. {testo}"
        figli = [{"type": "callout", "callout": {"rich_text": _txt(testo),
                                                 "icon": {"type": "emoji", "emoji": "🗓️"}, "color": "blue_background"}}]
        figli += tendine(SEZIONE, caricate)
        nostri = [*titoli(SEZIONE), "Chiarezza nei grafici"]  # l'ultima è la tendina del primo pacchetto Anfora
        if gioco:
            figli.append({"type": "code", "code": {"language": "json",
                                                   "rich_text": _txt(json.dumps(gioco, ensure_ascii=False))}})
        vecchi = [b["id"] for b in self._figli(pagina) if b["type"] in ("callout", "image", "code")
                  or b["type"] in ("heading_3", "toggle") and _plain(b[b["type"]].get("rich_text")) in nostri
                  or _plain((b.get("paragraph") or {}).get("rich_text")).startswith(AGGIORNATI)]
        self._req("PATCH", f"/blocks/{pagina}/children", json={"children": figli})
        for id_ in vecchi:
            self._req("DELETE", f"/blocks/{id_}")

    # ---------------------------------------------------------------- giornate e routine
    def sincronizza_giornate(self, giorni, fino_a):
        """Una riga per giorno concluso, allineata al Diario."""
        if not giorni:  # Diario vuoto o letto male: non si cestina niente
            return
        gia = {}
        for pagina in self.righe(DB_GIORNATE):
            d = _data(pagina["properties"].get("Data"))
            if d and d <= fino_a:
                gia.setdefault(d, []).append(pagina)
        for d, g in sorted(giorni.items()):
            if d > fino_a:
                continue
            titolo = ", ".join(g["muscoli"])
            vecchie = gia.pop(d, [])
            if vecchie:
                gia[d] = vecchie[1:]  # quelle in più si cestinano sotto
                p = vecchie[0]["properties"]
                uguale = (_plain(p["Giorno"]["title"]), _scelta(p.get("Principale")), _scelta(p.get("Luogo")),
                          p["Serie"]["number"]) == (titolo, g["principale"], g["luogo"], g["serie"])
                if uguale:
                    continue
            corpo = {"icon": {"type": "emoji", "emoji": ICONE[g["principale"]]}, "properties": {
                "Giorno": {"title": _txt(titolo)}, "Data": {"date": {"start": d.isoformat()}},
                "Muscoli": {"multi_select": [{"name": m} for m in g["muscoli"]]},
                "Principale": {"select": {"name": g["principale"]}}, "Luogo": {"select": {"name": g["luogo"]}},
                "Serie": {"number": g["serie"]}}}
            if vecchie:
                self._req("PATCH", f"/pages/{vecchie[0]['id']}", json=corpo)
            else:
                self._req("POST", "/pages", json={"parent": {"database_id": DB_GIORNATE}, **corpo})
        for pagine in gia.values():
            for pagina in pagine:
                self._req("PATCH", f"/pages/{pagina['id']}", json={"archived": True})

    def ultima_volta(self, date_per_giornata, oggi):
        """Porta «Ultima volta» delle routine di casa alla data più recente del Diario, solo in avanti."""
        routine = self.righe(DB_ROUTINE)
        for giornata, d in sorted(date_per_giornata.items()):
            if giornata.startswith("Palestra") or d > oggi:
                continue
            prefisso = giornata.split(" · ")[0] + " · "
            trovate = [r for r in routine if _plain(r["properties"]["Routine"]["title"]).startswith(prefisso)]
            if len(trovate) != 1:
                print(f"Routine non trovata per {giornata}: «Ultima volta» non aggiornata.")
                continue
            attuale = _data(trovate[0]["properties"].get("Ultima volta"))
            if not attuale or d > attuale:
                self._req("PATCH", f"/pages/{trovate[0]['id']}",
                          json={"properties": {"Ultima volta": {"date": {"start": d.isoformat()}}}})
