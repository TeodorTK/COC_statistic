from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.queries import (
    clan_summary,
    cwl_player_rows,
    format_iso_time,
    format_bucharest_time,
    format_coc_time,
    get_app_state,
    leaderboard,
    list_classic_history,
    list_cwl_seasons,
    load_cwl_season,
    load_war,
    roster,
    weak_war_attacks,
)
from app.sync import player_stats, run_sync

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
templates.env.filters["coc_time"] = format_coc_time
templates.env.filters["ro_time"] = format_bucharest_time
templates.env.filters["iso_time"] = format_iso_time
templates.env.globals["clan_tag"] = get_settings().clan_tag_normalized


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    state = get_app_state(db)
    current_war = load_war(db, state.current_war_id) if state.active_mode == "war" else None
    cwl_season = None
    cwl_rows: list = []
    cwl_wars: list = []
    if state.active_mode == "cwl" and state.current_cwl_season_id:
        cwl_season = load_cwl_season(db, state.current_cwl_season_id)
        if cwl_season:
            cwl_rows = cwl_player_rows(cwl_season)
            cwl_wars = sorted(cwl_season.wars, key=lambda w: w.cwl_day or 0)

    recent_wars = list_classic_history(db, limit=5)
    top = leaderboard(db, limit=8)
    weak_attacks = weak_war_attacks(current_war)
    summary = clan_summary(db)

    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "state": state,
            "current_war": current_war,
            "cwl_season": cwl_season,
            "cwl_rows": cwl_rows,
            "cwl_wars": cwl_wars,
            "recent_wars": recent_wars,
            "leaderboard": top,
            "weak_attacks": weak_attacks,
            "summary": summary,
            "page": "dashboard",
        },
    )


@router.get("/war", response_class=HTMLResponse)
def war_page(request: Request, db: Session = Depends(get_db)):
    state = get_app_state(db)
    war = load_war(db, state.current_war_id) if state.active_mode == "war" else None
    return templates.TemplateResponse(
        request,
        "war.html",
        {"state": state, "war": war, "page": "war"},
    )


@router.get("/war/{war_id}", response_class=HTMLResponse)
def war_detail(request: Request, war_id: int, db: Session = Depends(get_db)):
    state = get_app_state(db)
    war = load_war(db, war_id)
    if not war:
        return RedirectResponse("/", status_code=302)
    return templates.TemplateResponse(
        request,
        "war.html",
        {"state": state, "war": war, "page": "istoric"},
    )


@router.get("/cwl", response_class=HTMLResponse)
def cwl_page(request: Request, db: Session = Depends(get_db)):
    state = get_app_state(db)
    season = None
    if state.current_cwl_season_id:
        season = load_cwl_season(db, state.current_cwl_season_id)
    elif list_cwl_seasons(db, limit=1):
        season = load_cwl_season(db, list_cwl_seasons(db, limit=1)[0].id)

    rows = cwl_player_rows(season) if season else []
    wars = sorted(season.wars, key=lambda w: w.cwl_day or 0) if season else []
    return templates.TemplateResponse(
        request,
        "cwl.html",
        {
            "state": state,
            "season": season,
            "rows": rows,
            "wars": wars,
            "page": "cwl",
        },
    )


@router.get("/cwl/{season_id}", response_class=HTMLResponse)
def cwl_detail(request: Request, season_id: int, db: Session = Depends(get_db)):
    state = get_app_state(db)
    season = load_cwl_season(db, season_id)
    if not season:
        return RedirectResponse("/cwl", status_code=302)
    rows = cwl_player_rows(season)
    wars = sorted(season.wars, key=lambda w: w.cwl_day or 0)
    return templates.TemplateResponse(
        request,
        "cwl.html",
        {
            "state": state,
            "season": season,
            "rows": rows,
            "wars": wars,
            "page": "istoric",
        },
    )


@router.get("/istoric", response_class=HTMLResponse)
def istoric_page(request: Request, db: Session = Depends(get_db)):
    state = get_app_state(db)
    wars = list_classic_history(db, limit=100)
    seasons = list_cwl_seasons(db, limit=50)
    return templates.TemplateResponse(
        request,
        "istoric.html",
        {
            "state": state,
            "wars": wars,
            "seasons": seasons,
            "page": "istoric",
        },
    )


@router.get("/jucator/{player_tag}", response_class=HTMLResponse)
def player_page(request: Request, player_tag: str, db: Session = Depends(get_db)):
    state = get_app_state(db)
    tag = player_tag if player_tag.startswith("#") else f"#{player_tag}"
    # URL may encode # as %23 — FastAPI already decodes
    stats = player_stats(db, tag)
    if stats["player"] is None and not stats["participations"]:
        return RedirectResponse("/", status_code=302)
    return templates.TemplateResponse(
        request,
        "jucator.html",
        {"state": state, "stats": stats, "page": "jucatori"},
    )


@router.get("/jucatori", response_class=HTMLResponse)
def players_page(request: Request, db: Session = Depends(get_db)):
    state = get_app_state(db)
    players = roster(db)
    board = leaderboard(db, limit=50)
    return templates.TemplateResponse(
        request,
        "jucatori.html",
        {
            "state": state,
            "players": players,
            "leaderboard": board,
            "page": "jucatori",
        },
    )


@router.post("/sync")
def trigger_sync(db: Session = Depends(get_db)):
    run_sync(db)
    return RedirectResponse("/", status_code=303)
