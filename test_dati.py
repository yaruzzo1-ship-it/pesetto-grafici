import tempfile
from datetime import date
from pathlib import Path

from dati import consigli, date_per_luogo, giorni, media_errore, misura, storia, ultime_date
from disegni import disegna

D = date(2026, 12, 10)


def riga(nome="Panca piana", giornata="A · Spinta", data="2026-12-10", serie=(8, 8), kg=30, nota=""):
    """Una riga del Diario come la restituisce Notion."""
    scelta = lambda t: {"select": {"name": t} if t else None}
    p = {"Data": {"date": {"start": data} if data else None}, "Routine": scelta(giornata), "Esercizio": scelta(nome),
         "Peso kg": {"number": kg}, "Note": {"rich_text": [{"plain_text": nota}] if nota else []}}
    for i in range(4):
        p[f"Serie {i + 1}"] = {"number": serie[i] if i < len(serie) else None}
    return {"properties": p}


RIGA_VUOTA = riga(nome="", giornata="", data="", serie=(), kg=None)


def test_storia_unisce_le_righe_della_stessa_seduta():
    s = storia([riga(serie=(8, 8), kg=30, nota="dura"), riga(serie=(6,), kg=None)])
    assert s == {("A · Spinta", "Panca piana"): {D: [(30.0, 8, "dura"), (30.0, 8, "dura"), (0.0, 6, "")]}}


def test_riga_vuota_o_senza_routine_ignorata():
    assert storia([RIGA_VUOTA, riga(giornata="")]) == {}
    assert giorni([RIGA_VUOTA, riga(giornata="")], {}) == {}


def test_massimale():
    assert misura({D: [(30.0, 10, "")]}) == ([(D, 40.0)], True)


def test_corpo_libero_conta_le_ripetizioni():
    assert misura({D: [(0.0, 10, ""), (0.0, 8, "")]}) == ([(D, 18)], False)


def test_errore():
    media, errore = media_errore([1, 2, 3])
    assert media == 2 and abs(errore - 3 ** -0.5) < 1e-12


def test_giorno_solo_addome_e_altro():
    assert giorni([riga("Crunch")], {"Crunch": "Addome"})[D] == {
        "muscoli": ["Altro"], "principale": "Altro", "luogo": "A casa", "serie": 2}


def test_esercizio_nuovo_senza_gruppo():
    assert giorni([riga("Nuovo")], {})[D]["principale"] == "Altro"


def test_principale_e_il_gruppo_con_piu_serie():
    righe = [riga("Curl", serie=(8, 8, 8)), riga("Panca piana", serie=(8,)), riga("Lat machine", serie=(8, 8, 8),
             giornata="Palestra · Tirata"), riga("Lat machine", serie=(8, 8), giornata="Palestra · Tirata")]
    g = giorni(righe, {"Curl": "Braccia", "Panca piana": "Petto", "Lat machine": "Schiena"})[D]
    assert g == {"muscoli": ["Schiena", "Petto"], "principale": "Schiena", "luogo": "In palestra", "serie": 9}


def test_un_allenamento_di_sola_cardio_conta():
    assert giorni([riga("Cyclette", serie=(), kg=None)], {})[D]["serie"] == 0


def test_date_per_luogo_e_ultime_date():
    righe = [riga(data="2026-12-07"), riga(), riga("Leg press", "Palestra · Gambe", "2026-12-09")]
    assert date_per_luogo(righe) == {"casa": {date(2026, 12, 7), D}, "palestra": {date(2026, 12, 9)}}
    assert ultime_date(storia(righe)) == {"A · Spinta": D, "Palestra · Gambe": date(2026, 12, 9)}


def esercizio(nome, serie=2, massimo=10, giornata="A · Spinta", attivo=True):
    return {"tipo": "Esercizio", "giornata": giornata, "nome": nome, "serie": serie, "max": massimo, "attivo": attivo,
            "muscolo": "Petto"}


def test_consigli():
    righe = [riga(serie=(10, 10))]
    righe += [riga("Curl", data=d, serie=(8, 8), kg=10) for d in ("2026-11-20", "2026-11-27", "2026-12-04")]
    righe += [riga("Croci", data=d, serie=(n, n), kg=10) for d, n in
              (("2026-11-20", 6), ("2026-11-27", 7), ("2026-12-04", 8))]
    piano = [esercizio("Panca piana"), esercizio("Curl"), esercizio("Croci"), esercizio("Mai fatto")]
    assert consigli(storia(righe), piano) == ["Panca piana: rendi più difficile", "Curl: fermo"]


def test_consigli_solo_attivi_e_serie_tutte_fatte():
    righe = [riga(serie=(10,)), riga("Curl", serie=(10, 10))]
    assert consigli(storia(righe), [esercizio("Panca piana"), esercizio("Curl", attivo=False)]) == []


def test_file():
    righe = [riga(), riga("Stacco rumeno", "B · Gambe quad", "2026-12-08"),
             riga("Chest press", "Palestra · Spinta", "2026-12-05")]
    piano = [esercizio("Panca piana"), esercizio("Stacco rumeno", giornata="B · Gambe quad"),
             esercizio("Chest press", giornata="Palestra · Spinta"), esercizio("Pulley", giornata="Palestra · Tirata")]
    with tempfile.TemporaryDirectory() as cartella:
        file = disegna(storia(righe), piano, date_per_luogo(righe), Path(cartella))
        assert [p.name for p in file] == ["02_costanza.png", "03_casa_upper.png", "04_casa_gambe.png",
                                          "05_palestra_spinta.png"]
        assert all(p.stat().st_size > 5000 for p in file)


def test_panoramica_dopo_otto_sedute_e_diario_vuoto():
    righe = [riga(data=f"2026-11-{g:02d}", kg=20 + g) for g in range(1, 9)]
    with tempfile.TemporaryDirectory() as cartella:
        file = disegna(storia(righe), [esercizio("Panca piana")], date_per_luogo(righe), Path(cartella))
        assert file[0].name == "01_panoramica_casa.png"
        assert disegna({}, [], date_per_luogo([]), Path(cartella)) == []


def test_consigli_stesso_esercizio_due_volte_nella_giornata():
    piano = [esercizio("Curl", serie=2), esercizio("Curl", serie=1)]
    assert consigli(storia([riga("Curl", serie=(10, 10))]), piano) == []
    assert consigli(storia([riga("Curl", serie=(10, 10, 10))]), piano) == ["Curl: rendi più difficile"]


# Gira anche senza pytest.
if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("test_"):
            f()
            print("ok", nome)
