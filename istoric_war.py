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
worksheet_istoric = sh.worksheet("Istoric War")


def salveaza_istoric():
    print("Extragem membrii actuali și datele din războiul curent...")
    url_members = f"https://api.clashofclans.com/v1/clans/{CLAN_TAG}/members"
    resp_members = requests.get(url_members, headers=HEADERS).json()
    membri_clan = {m["tag"]: m["name"] for m in resp_members.get("items", [])}

    url_war = f"https://api.clashofclans.com/v1/clans/{CLAN_TAG}/currentwar"
    data_war = requests.get(url_war, headers=HEADERS).json()

    if data_war.get("state") != "warEnded":
        print("Războiul încă nu s-a terminat sau e în pregătire. Nu salvăm date parțiale.")
        return

    data_final_war = data_war.get("endTime")
    adversar = data_war.get("opponent", {}).get("name", "Necunoscut")
    nume_war = f"{data_final_war[:8]} vs {adversar}"

    coloana_date = worksheet_istoric.col_values(1)
    if nume_war in coloana_date:
        print(f"Războiul {nume_war} a fost deja salvat în istoric!")
        return

    participanti_war = {m["tag"]: m for m in data_war.get("clan", {}).get("members", [])}
    randuri_noi = []

    for tag, nume in membri_clan.items():
        if tag not in participanti_war:
            randuri_noi.append([nume_war, nume, tag, "Nu a participat", "-", "-", "-", "-", "-"])
        else:
            date_jucator = participanti_war[tag]
            atacuri = date_jucator.get("attacks", [])
            nr_atacuri = len(atacuri)
            stele_1, proc_1 = ("Nu a atacat", "-") if nr_atacuri < 1 else (atacuri[0].get("stars"), f"{atacuri[0].get('destructionPercentage')}%")
            stele_2, proc_2 = ("Nu a atacat", "-") if nr_atacuri < 2 else (atacuri[1].get("stars"), f"{atacuri[1].get('destructionPercentage')}%")
            randuri_noi.append([nume_war, nume, tag, "A participat", nr_atacuri, stele_1, proc_1, stele_2, proc_2])

    print(f"Salvăm {len(randuri_noi)} rânduri în istoric...")
    worksheet_istoric.append_rows(randuri_noi)
    print("Istoricul a fost actualizat cu succes!")


if __name__ == "__main__":
    salveaza_istoric()
