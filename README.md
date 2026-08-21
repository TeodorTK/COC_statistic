# COC Stats

Dashboard pentru war-uri și CWL ale clanului, cu istoric în bază de date și sync automat din API Clash of Clans.

## Stack

- **Python / FastAPI** — backend + pagini (Jinja)
- **SQLite** — bază locală (`data/coc_stats.db`)
- **APScheduler** — sync la fiecare 30 de minute (configurabil)

## Pornire locală

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Editează .env: pune COC_API_KEY (cheia trebuie să permită IP-ul de pe care rulezi)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Deschide: http://127.0.0.1:8000

## Docker

```bash
cp .env.example .env
# completează COC_API_KEY
docker compose up -d --build
```

Local: http://127.0.0.1:8000 (doar serviciul `web`, sau prin Caddy pe port 80 dacă `DOMAIN=localhost`).

### HTTPS pe VPS (DuckDNS + Caddy)

1. Creează un subdomeniu pe [DuckDNS](https://www.duckdns.org) și pointează-l la IPv4-ul VPS.
2. În `.env` pe server: `DOMAIN=numele-tau.duckdns.org`
3. Deschide în firewall porturile **80** și **443**.
4. `docker compose up -d --build`
5. Acces: `https://numele-tau.duckdns.org`

## Pagini

| Rută | Rol |
|------|-----|
| `/` | Dashboard |
| `/war` | War clasic curent |
| `/cwl` | Tabel CWL |
| `/istoric` | Wars + sezoane finalizate |
| `/jucatori` | Clasament + roster |
| `/jucator/{tag}` | Profil jucător |
| `POST /sync` | Sync manual |

## Note

- War și CWL: aplicația afișează modul activ (nu ambele „live” odată). CWL are prioritate când există grup de ligă.
- Istoricul începe din momentul în care app-ul rulează (fără migrare din Sheets).
- Nu pune chei API în Git. Folosește doar `.env`.
- Scripturile vechi (`current_war.py`, etc.) rămân ca referință; aplicația nouă nu mai folosește Google Sheets.
