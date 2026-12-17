import json
import tempfile
from datetime import date
from pathlib import Path

from notion import DB_GIORNATE, DB_PIANO, DB_ROUTINE, Notion

IERI, OGGI = date(2026, 12, 13), date(2026, 12, 14)


class Risposta:
    def __init__(self, codice, dati, intestazioni=None):
        self.status_code, self._dati, self.headers = codice, dati, intestazioni or {}
        self.text = json.dumps(dati)
        self.content = self.text.encode()

    def json(self):
        return self._dati


class Finto:
    """Quel tanto di Notion che serve: blocchi di una pagina, righe dei database, scritture annotate."""

    def __init__(self, blocchi=(), db=None, guasta=lambda metodo, percorso: None):
        self.blocchi, self.db, self.guasta = list(blocchi), db or {}, guasta
        self.scritture = []

    def request(self, metodo, url, timeout=None, **kw):
        percorso = url.split("/v1", 1)[1]
        guasto = self.guasta(metodo, percorso)
        if guasto:
            return guasto
        corpo = kw.get("json")
        if metodo == "POST" and percorso.endswith("/query"):
            return Risposta(200, {"results": self.db.get(percorso.split("/")[2], []), "has_more": False})
        if metodo == "GET":
            return Risposta(200, {"results": self.blocchi if "/pagina/" in percorso else [], "has_more": False})
        if percorso == "/file_uploads":
            return Risposta(200, {"id": "file"})
        if percorso.endswith("/send"):
            return Risposta(200, {})
        self.scritture.append((metodo, percorso, corpo))
        return Risposta(200, {"id": "nuovo", "results": [{"id": "nuovo"}]})


def notion(finto):
    return Notion("t", sessione=finto, passo=0)


def blocco(id_, tipo, testo=""):
    return {"id": id_, "type": tipo, tipo: {"rich_text": [{"plain_text": testo}]}}


def pubblica(finto):
    with tempfile.TemporaryDirectory() as cartella:
        png = Path(cartella) / "02_costanza.png"
        png.write_bytes(b"x")
        notion(finto).pubblica("pagina", [png])


def test_grafici_nuovi_poi_via_i_vecchi_e_i_tuoi_appunti_restano():
    f = Finto([blocco("vecchio-richiamo", "callout"), blocco("appunto", "paragraph", "miei appunti"),
               blocco("vecchia-data", "paragraph", "Aggiornati il 13/12/2026 06:15"), blocco("vecchia", "image")])
    pubblica(f)
    (metodo, percorso, corpo), *tolti = f.scritture
    assert (metodo, percorso) == ("PATCH", "/blocks/pagina/children")
    assert [b["type"] for b in corpo["children"]] == ["callout", "image"]
    riquadro = corpo["children"][0]["callout"]
    assert riquadro["color"] == "blue_background"
    testo = riquadro["rich_text"][0]["text"]["content"]  # solo la data, niente consigli
    assert testo.startswith("Aggiornati il ") and len(testo) == len("Aggiornati il 14/12/2026 06:15")
    assert [(m, p) for m, p, _ in tolti] == [("DELETE", "/blocks/vecchio-richiamo"), ("DELETE", "/blocks/vecchia-data"),
                                             ("DELETE", "/blocks/vecchia")]


def test_se_il_caricamento_fallisce_i_vecchi_restano():
    f = Finto([blocco("vecchia", "image")],
              guasta=lambda m, p: Risposta(500, {}) if p == "/file_uploads" else None)
    try:
        pubblica(f)
        raise AssertionError("doveva fallire")
    except RuntimeError:
        pass
    assert f.scritture == []


def test_429_si_riprova():
    volte = []

    def guasta(m, p):
        volte.append(1)
        return Risposta(429, {}, {"Retry-After": "0"}) if len(volte) == 1 else None

    assert notion(Finto(db={"db": [{"id": 1}]}, guasta=guasta)).righe("db") == [{"id": 1}]
    assert len(volte) == 2


def giornata(id_, data, muscoli, luogo="A casa", serie=8):
    return {"id": id_, "properties": {
        "Giorno": {"title": [{"plain_text": ", ".join(muscoli)}]}, "Data": {"date": {"start": data.isoformat()}},
        "Principale": {"select": {"name": muscoli[0]}}, "Luogo": {"select": {"name": luogo}},
        "Serie": {"number": serie}}}


def giorno(*muscoli, serie=8):
    return {"muscoli": list(muscoli), "principale": muscoli[0], "luogo": "A casa", "serie": serie}


def test_giornate_oggi_no_uguali_no_cambiate_si():
    righe = [giornata("uguale", date(2026, 12, 10), ["Petto"]), giornata("cambiata", date(2026, 12, 11), ["Gambe"]),
             giornata("sparita", date(2026, 12, 12), ["Spalle"]), giornata("doppia", date(2026, 12, 10), ["Petto"])]
    f = Finto(db={DB_GIORNATE: righe})
    notion(f).sincronizza_giornate({date(2026, 12, 10): giorno("Petto"), date(2026, 12, 11): giorno("Schiena"),
                                    IERI: giorno("Petto", "Spalle"), OGGI: giorno("Gambe")}, IERI)
    fatte = sorted((m, p, bool(c.get("archived"))) for m, p, c in f.scritture)
    assert fatte == [("PATCH", "/pages/cambiata", False), ("PATCH", "/pages/doppia", True),
                     ("PATCH", "/pages/sparita", True), ("POST", "/pages", False)]
    nuova = next(c for m, _, c in f.scritture if m == "POST")
    assert nuova["icon"]["emoji"] == "🟦"
    assert nuova["properties"]["Giorno"]["title"][0]["text"]["content"] == "Petto, Spalle"


def test_diario_vuoto_non_cestina_nulla():
    f = Finto(db={DB_GIORNATE: [giornata("x", IERI, ["Petto"])]})
    notion(f).sincronizza_giornate({}, IERI)
    assert f.scritture == []


def routine(id_, titolo, ultima):
    return {"id": id_, "properties": {"Routine": {"title": [{"plain_text": titolo}]},
                                      "Ultima volta": {"date": {"start": ultima} if ultima else None}}}


def test_ultima_volta_solo_avanti_e_solo_casa():
    f = Finto(db={DB_ROUTINE: [routine("a", "A · Spinta (petto)", "2026-12-07"), routine("b", "B · Gambe", "2026-12-13"),
                               routine("c", "C · Tirata", None)]})
    notion(f).ultima_volta({"A · Spinta": IERI, "B · Gambe quad": date(2026, 12, 8), "C · Tirata": IERI,
                            "D · Upper": IERI, "Palestra · Spinta": IERI, "E · Gambe post": date(2027, 1, 1)}, OGGI)
    assert [(p, c["properties"]["Ultima volta"]["date"]["start"]) for _, p, c in f.scritture] == [
        ("/pages/a", "2026-12-13"), ("/pages/c", "2026-12-13")]


def test_piano():
    scelta = lambda t: {"select": {"name": t}}
    riga = {"properties": {"Esercizio": {"title": [{"plain_text": "Curl"}]}, "Tipo": scelta("Esercizio"),
                           "Giornata": scelta("C · Tirata"), "Muscolo": scelta("Braccia"), "Serie": {"number": 3},
                           "Rip max": {"number": 12}, "Attivo": {"checkbox": True}}}
    f = Finto(db={DB_PIANO: [riga]})
    assert notion(f).piano() == [{"tipo": "Esercizio", "giornata": "C · Tirata", "nome": "Curl", "muscolo": "Braccia",
                                  "serie": 3, "max": 12, "attivo": True}]


def test_livello_nel_richiamo_e_json_in_un_blocco_codice_che_si_rifa():
    gioco = {"livello": 7, "xp": 1240, "titolo": "Atleta", "gruppi": {"Petto": {"livello": 6}, "Schiena": {"livello": 8},
                                                                     "Gambe": {"livello": 5}, "Spalle": {"livello": 7}}}
    f = Finto([blocco("vecchio-json", "code", "{}"), blocco("appunto", "paragraph", "miei appunti")])
    with tempfile.TemporaryDirectory() as cartella:
        png = Path(cartella) / "02_costanza.png"
        png.write_bytes(b"x")
        notion(f).pubblica("pagina", [png], gioco)
    (_, _, corpo), *tolti = f.scritture
    assert [b["type"] for b in corpo["children"]] == ["callout", "image", "code"]
    testo = corpo["children"][0]["callout"]["rich_text"][0]["text"]["content"]
    assert testo.startswith("Livello 7, 1240 XP · Petto 6 · Schiena 8 · Gambe 5 · Spalle 7. Aggiornati il ")
    codice = corpo["children"][2]["code"]
    assert codice["language"] == "json" and json.loads(codice["rich_text"][0]["text"]["content"]) == gioco
    assert [(m, p) for m, p, _ in tolti] == [("DELETE", "/blocks/vecchio-json")]


# Gira anche senza pytest.
if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("test_"):
            f()
            print("ok", nome)
