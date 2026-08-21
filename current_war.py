"""Script legacy — preferă aplicația FastAPI (app/). Păstrat doar ca referință."""
import os

import gspread
import requests
from dotenv import load_dotenv

load_dotenv()

COC_API_KEY = os.getenv("COC_API_KEY", "")
CLAN_TAG = os.getenv("CLAN_TAG", "#C9G98LUR").replace("#", "%23")
HEADERS = {"Authorization": f"Bearer {COC_API_KEY}"}
GOOGLE_CREDENTIALS = os.getenv("GOOGLE_CREDENTIALS", "coc-stats-503219-f5a05fd988a2.json")

gc = gspread.service_account(filename=GOOGLE_CREDENTIALS)
sh = gc.open("CoC - Statistici Clan")
worksheet = sh.worksheet("War Curent")


def actualizeaza_war():
    print("Se extrag datele despre războiul curent...")
    url = f"https://api.clashofclans.com/v1/clans/{CLAN_TAG}/currentwar"
    response = requests.get(url, headers=HEADERS)
    if response.status_code != 200:
        print(f"Eroare la conectare: {response.status_code} - {response.text}")
        return

    data = response.json()
    stare_war = data.get("state")
    if stare_war == "notInWar":
        print("Clanul nu este într-un război în acest moment.")
        return

    adversar = data.get("opponent", {}).get("name")
    print(f"Stare: {stare_war} | Adversar: {adversar}")

    randuri_tabel = [
        [
            "Poziție Hartă",
            "Nume Jucător",
            "Nivel TH",
            "Atacuri Făcute",
            "Total Stele",
            "Stele Atac 1",
            "Procent Atac 1",
            "Stele Atac 2",
            "Procent Atac 2",
        ]
    ]

    membri_clan = sorted(
        data.get("clan", {}).get("members", []),
        key=lambda x: x.get("mapPosition", 999),
    )

    for member in membri_clan:
        atacuri = member.get("attacks", [])
        nr_atacuri = len(atacuri)
        stele_1, procent_1 = "Nu a atacat", "-"
        stele_2, procent_2 = "Nu a atacat", "-"
        total_stele = 0

        if nr_atacuri > 0:
            stele = atacuri[0].get("stars")
            stele_1 = stele
            procent_1 = f"{atacuri[0].get('destructionPercentage')}%"
            total_stele += stele
        if nr_atacuri > 1:
            stele = atacuri[1].get("stars")
            stele_2 = stele
            procent_2 = f"{atacuri[1].get('destructionPercentage')}%"
            total_stele += stele

        randuri_tabel.append(
            [
                member.get("mapPosition"),
                member.get("name"),
                member.get("townhallLevel"),
                nr_atacuri,
                total_stele,
                stele_1,
                procent_1,
                stele_2,
                procent_2,
            ]
        )

    print("Se scriu datele de war în Google Sheets...")
    worksheet.clear()
    worksheet.update("A1", randuri_tabel)
    print("Datele despre war au fost actualizate cu succes!")


if __name__ == "__main__":
    actualizeaza_war()
