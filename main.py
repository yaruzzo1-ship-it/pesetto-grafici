"""Ogni mattina: giornate, «Ultima volta», grafici a partire dal Diario."""
import os
import tempfile
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from dati import date_per_luogo, gioco, giorni, storia, ultime_date
from disegni import disegna
from notion import DB_DIARIO, PAGINA_GRAFICI, Notion


def main():
    notion = Notion(os.environ["NOTION_TOKEN"])
    diario = notion.righe(DB_DIARIO)
    piano = notion.piano()
    fatto = storia(diario)
    if not fatto:
        raise SystemExit("Diario vuoto: non tocco niente.")
    oggi = datetime.now(ZoneInfo("Europe/Rome")).date()
    # per un nome ripetuto vale la riga attiva
    muscoli = {r["nome"]: r["muscolo"] for r in sorted(piano, key=lambda r: r["attivo"]) if r["muscolo"]}

    notion.sincronizza_giornate(giorni(diario, muscoli), oggi - timedelta(days=1))
    notion.ultima_volta(ultime_date(fatto), oggi)
    with tempfile.TemporaryDirectory() as cartella:
        immagini = disegna(fatto, piano, date_per_luogo(diario), cartella)
        notion.pubblica(PAGINA_GRAFICI, immagini, gioco(fatto, muscoli, oggi.isoformat()))
    print(f"Fatto: {len(diario)} righe lette, {len(immagini)} grafici.")  # nei log nessun dato


if __name__ == "__main__":
    main()
