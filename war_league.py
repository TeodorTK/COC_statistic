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
worksheet = sh.worksheet("War League")


def genereaza_log_cwl():
    print("Se extrag toți membrii din clan...")
    url_members = f"https://api.clashofclans.com/v1/clans/{CLAN_TAG}/members"
    resp_members = requests.get(url_members, headers=HEADERS)
    if resp_members.status_code != 200:
        print("Eroare la extragerea membrilor din clan.")
        return

    membri_data = resp_members.json().get("items", [])
    statistici_jucatori = {}
    for m in membri_data:
        statistici_jucatori[m["tag"]] = {
            "nume": m["name"],
            "zile_jucate": 0,
            "atacuri_date": 0,
            "total_stele": 0,
            "zile": [{"stele": "-", "procent": "-"} for _ in range(7)],
        }

    print("Se accesează datele ligii (CWL)...")
    url_cwl = f"https://api.clashofclans.com/v1/clans/{CLAN_TAG}/currentwar/leaguegroup"
    resp_cwl = requests.get(url_cwl, headers=HEADERS)

    if resp_cwl.status_code == 404:
        print("Clanul nu este momentan înregistrat într-un sezon activ de CWL.")
        return
    if resp_cwl.status_code != 200:
        print(f"Eroare CWL: {resp_cwl.status_code}")
        return

    cwl_data = resp_cwl.json()
    runde = cwl_data.get("rounds", [])
    tag_real_clan = CLAN_TAG.replace("%23", "#")

    for zi_index, runda in enumerate(runde):
        if zi_index >= 7:
            break
        for war_tag in runda.get("warTags", []):
            if war_tag == "#0":
                continue
            tag_curat = war_tag.replace("#", "%23")
            url_war = f"https://api.clashofclans.com/v1/clanwarleagues/wars/{tag_curat}"
            resp_war = requests.get(url_war, headers=HEADERS).json()
            clan_tag_1 = resp_war.get("clan", {}).get("tag")
            clan_tag_2 = resp_war.get("opponent", {}).get("tag")
            if tag_real_clan not in [clan_tag_1, clan_tag_2]:
                continue

            stare_war = resp_war.get("state")
            print(f"Am găsit date pentru Ziua {zi_index + 1} (Stare: {stare_war})...")
            partea_noastra = resp_war["clan"] if clan_tag_1 == tag_real_clan else resp_war["opponent"]

            for member in partea_noastra.get("members", []):
                m_tag = member["tag"]
                if m_tag not in statistici_jucatori:
                    statistici_jucatori[m_tag] = {
                        "nume": member["name"],
                        "zile_jucate": 0,
                        "atacuri_date": 0,
                        "total_stele": 0,
                        "zile": [{"stele": "-", "procent": "-"} for _ in range(7)],
                    }
                if stare_war == "preparation":
                    statistici_jucatori[m_tag]["zile"][zi_index] = {"stele": "În pregătire", "procent": "-"}
                else:
                    statistici_jucatori[m_tag]["zile_jucate"] += 1
                    statistici_jucatori[m_tag]["zile"][zi_index] = {"stele": "Nu a atacat", "procent": "-"}
                    atacuri = member.get("attacks", [])
                    if atacuri:
                        stele = atacuri[0]["stars"]
                        procent = atacuri[0]["destructionPercentage"]
                        statistici_jucatori[m_tag]["atacuri_date"] += 1
                        statistici_jucatori[m_tag]["total_stele"] += stele
                        statistici_jucatori[m_tag]["zile"][zi_index] = {
                            "stele": stele,
                            "procent": f"{procent}%",
                        }
            break

    antet = [
        "Nr. Clan",
        "Nume Jucător",
        "Atacuri totale",
        "Atacuri Date",
        "Total Stele",
        "Stele Z1",
        "Procent Z1",
        "Stele Z2",
        "Procent Z2",
        "Stele Z3",
        "Procent Z3",
        "Stele Z4",
        "Procent Z4",
        "Stele Z5",
        "Procent Z5",
        "Stele Z6",
        "Procent Z6",
        "Stele Z7",
        "Procent Z7",
    ]
    randuri_tabel = [antet]
    for index, j in enumerate(statistici_jucatori.values(), start=1):
        rand_jucator = [index, j["nume"], j["zile_jucate"], j["atacuri_date"], j["total_stele"]]
        for zi in j["zile"]:
            rand_jucator.extend([zi["stele"], zi["procent"]])
        randuri_tabel.append(rand_jucator)

    print("Se scriu datele CWL în Google Sheets...")
    worksheet.clear()
    worksheet.update("A1", randuri_tabel)
    print("Logul de CWL a fost generat cu succes pe foaia 'War League'!")


if __name__ == "__main__":
    genereaza_log_cwl()
