from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.coc_client import CocApiError, CocClient
from app.config import Settings, get_settings
from app.models import (
    AppState,
    CwlSeason,
    Player,
    SyncLog,
    War,
    WarAttack,
    WarParticipation,
)

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _our_side(war_data: dict[str, Any], clan_tag: str) -> dict[str, Any]:
    clan = war_data.get("clan") or {}
    opponent = war_data.get("opponent") or {}
    if clan.get("tag") == clan_tag:
        return clan
    if opponent.get("tag") == clan_tag:
        return opponent
    return clan


def _their_side(war_data: dict[str, Any], clan_tag: str) -> dict[str, Any]:
    clan = war_data.get("clan") or {}
    opponent = war_data.get("opponent") or {}
    if clan.get("tag") == clan_tag:
        return opponent
    if opponent.get("tag") == clan_tag:
        return clan
    return opponent


def _compute_result(clan_stars: int, clan_dest: float, opp_stars: int, opp_dest: float, state: str) -> str | None:
    if state != "warEnded":
        return None
    if clan_stars > opp_stars:
        return "win"
    if clan_stars < opp_stars:
        return "lose"
    if clan_dest > opp_dest:
        return "win"
    if clan_dest < opp_dest:
        return "lose"
    return "tie"


def _upsert_player(db: Session, tag: str, name: str, th: int | None = None) -> Player:
    player = db.get(Player, tag)
    if player is None:
        player = Player(tag=tag, name=name, town_hall_level=th)
        db.add(player)
    else:
        player.name = name
        if th is not None:
            player.town_hall_level = th
    return player


def _get_or_create_app_state(db: Session) -> AppState:
    state = db.get(AppState, 1)
    if state is None:
        state = AppState(id=1, active_mode="idle", last_sync_status="never")
        db.add(state)
        db.flush()
    return state


def _replace_participations(
    db: Session,
    war: War,
    members: list[dict[str, Any]],
    *,
    attacks_expected: int,
) -> None:
    war.participations.clear()
    db.flush()

    for member in members:
        tag = member["tag"]
        name = member.get("name", tag)
        th = member.get("townhallLevel")
        _upsert_player(db, tag, name, th)

        attacks = member.get("attacks") or []
        stars_total = sum(a.get("stars", 0) for a in attacks)
        destruction_total = sum(float(a.get("destructionPercentage", 0)) for a in attacks)

        part = WarParticipation(
            war_id=war.id,
            player_tag=tag,
            player_name=name,
            town_hall_level=th,
            map_position=member.get("mapPosition"),
            participated=True,
            attacks_used=len(attacks),
            stars_total=stars_total,
            destruction_total=destruction_total,
        )
        db.add(part)
        db.flush()

        for idx, attack in enumerate(attacks, start=1):
            if idx > attacks_expected:
                break
            db.add(
                WarAttack(
                    participation_id=part.id,
                    attack_index=idx,
                    stars=attack.get("stars", 0),
                    destruction=float(attack.get("destructionPercentage", 0)),
                    defender_tag=attack.get("defenderTag"),
                    order=attack.get("order"),
                )
            )


def _apply_war_fields(
    war: War,
    war_data: dict[str, Any],
    clan_tag: str,
    *,
    war_type: str,
    cwl_season_id: int | None = None,
    cwl_day: int | None = None,
    cwl_war_tag: str | None = None,
) -> None:
    ours = _our_side(war_data, clan_tag)
    theirs = _their_side(war_data, clan_tag)
    state = war_data.get("state", "unknown")

    war.war_type = war_type
    war.state = state
    war.opponent_name = theirs.get("name")
    war.opponent_tag = theirs.get("tag")
    war.team_size = war_data.get("teamSize")
    war.attacks_per_member = war_data.get("attacksPerMember") or (1 if war_type == "cwl" else 2)
    war.preparation_start = war_data.get("preparationStartTime")
    war.start_time = war_data.get("startTime")
    war.end_time = war_data.get("endTime")
    war.clan_stars = int(ours.get("stars") or 0)
    war.clan_destruction = float(ours.get("destructionPercentage") or 0)
    war.clan_attacks_used = int(ours.get("attacks") or 0)
    war.opponent_stars = int(theirs.get("stars") or 0)
    war.opponent_destruction = float(theirs.get("destructionPercentage") or 0)
    war.result = _compute_result(
        war.clan_stars, war.clan_destruction, war.opponent_stars, war.opponent_destruction, state
    )
    war.is_final = state == "warEnded"
    war.cwl_season_id = cwl_season_id
    war.cwl_day = cwl_day
    war.cwl_war_tag = cwl_war_tag


def sync_classic_war(db: Session, client: CocClient, settings: Settings) -> War | None:
    data = client.get_current_war()
    if not data:
        return None

    state = data.get("state")
    if state == "notInWar":
        return None

    clan_tag = settings.clan_tag_normalized
    prep = data.get("preparationStartTime") or ""
    opponent_tag = (_their_side(data, clan_tag).get("tag") or "unknown")
    unique_key = f"classic:{prep}:{opponent_tag}"

    war = db.scalar(select(War).where(War.unique_key == unique_key))
    if war is None:
        war = War(unique_key=unique_key, war_type="classic", state=state or "unknown")
        db.add(war)
        db.flush()

    _apply_war_fields(war, data, clan_tag, war_type="classic")
    ours = _our_side(data, clan_tag)
    members = ours.get("members") or []
    _replace_participations(db, war, members, attacks_expected=war.attacks_per_member or 2)
    db.flush()
    return war


def sync_cwl(db: Session, client: CocClient, settings: Settings) -> CwlSeason | None:
    group = client.get_cwl_group()
    if not group:
        return None

    clan_tag = settings.clan_tag_normalized
    rounds = group.get("rounds") or []
    season_label = group.get("season") or ""
    first_war_tag = None
    for runda in rounds:
        for tag in runda.get("warTags") or []:
            if tag and tag != "#0":
                first_war_tag = tag
                break
        if first_war_tag:
            break

    season_key = f"cwl:{season_label}:{first_war_tag or group.get('state', 'unknown')}"
    season = db.scalar(select(CwlSeason).where(CwlSeason.season_key == season_key))
    if season is None:
        # fallback: reuse open season by matching season label if present
        if season_label:
            season = db.scalar(select(CwlSeason).where(CwlSeason.season == season_label))
        if season is None:
            season = CwlSeason(season_key=season_key, state=group.get("state", "unknown"), season=season_label or None)
            db.add(season)
            db.flush()
        else:
            season.season_key = season_key

    season.state = group.get("state", season.state)
    if season_label:
        season.season = season_label

    for day_index, runda in enumerate(rounds):
        if day_index >= 7:
            break
        for war_tag in runda.get("warTags") or []:
            if not war_tag or war_tag == "#0":
                continue
            war_data = client.get_cwl_war(war_tag)
            if not war_data:
                continue
            clan1 = (war_data.get("clan") or {}).get("tag")
            clan2 = (war_data.get("opponent") or {}).get("tag")
            if clan_tag not in (clan1, clan2):
                continue

            unique_key = f"cwl:{war_tag}"
            war = db.scalar(select(War).where(War.unique_key == unique_key))
            if war is None:
                war = War(unique_key=unique_key, war_type="cwl", state=war_data.get("state", "unknown"))
                db.add(war)
                db.flush()

            _apply_war_fields(
                war,
                war_data,
                clan_tag,
                war_type="cwl",
                cwl_season_id=season.id,
                cwl_day=day_index + 1,
                cwl_war_tag=war_tag,
            )
            ours = _our_side(war_data, clan_tag)
            _replace_participations(
                db, war, ours.get("members") or [], attacks_expected=1
            )
            break

    db.flush()
    return season


def run_sync(db: Session, settings: Settings | None = None) -> SyncLog:
    settings = settings or get_settings()
    started = _utcnow()
    log = SyncLog(started_at=started, status="running", mode="idle", message=None)
    db.add(log)
    db.flush()

    app_state = _get_or_create_app_state(db)

    if not settings.coc_api_key or settings.coc_api_key == "your_api_key_here":
        log.status = "skipped"
        log.mode = "idle"
        log.message = "Lipsește COC_API_KEY în .env"
        log.finished_at = _utcnow()
        app_state.last_sync_at = log.finished_at
        app_state.last_sync_status = log.status
        app_state.last_sync_message = log.message
        db.commit()
        return log

    client = CocClient(settings)

    try:
        # Actualizează roster clan
        for member in client.get_clan_members():
            _upsert_player(db, member["tag"], member["name"], None)

        cwl_season = sync_cwl(db, client, settings)
        classic_war = None if cwl_season else sync_classic_war(db, client, settings)

        if cwl_season:
            app_state.active_mode = "cwl"
            app_state.current_cwl_season_id = cwl_season.id
            app_state.current_war_id = None
            log.mode = "cwl"
            log.message = f"CWL sincronizat (stare: {cwl_season.state})"
        elif classic_war:
            app_state.active_mode = "war"
            app_state.current_war_id = classic_war.id
            app_state.current_cwl_season_id = None
            log.mode = "war"
            log.message = (
                f"War vs {classic_war.opponent_name or '?'} ({classic_war.state})"
            )
        else:
            app_state.active_mode = "idle"
            app_state.current_war_id = None
            app_state.current_cwl_season_id = None
            log.mode = "idle"
            log.message = "Niciun war / CWL activ"

        log.status = "ok"
        log.finished_at = _utcnow()
        app_state.last_sync_at = log.finished_at
        app_state.last_sync_status = log.status
        app_state.last_sync_message = log.message
        db.commit()
        logger.info("Sync OK: %s — %s", log.mode, log.message)
        return log

    except CocApiError as exc:
        db.rollback()
        # reopen log in new transaction
        app_state = _get_or_create_app_state(db)
        log = SyncLog(
            started_at=started,
            finished_at=_utcnow(),
            status="error",
            mode="idle",
            message=str(exc),
        )
        db.add(log)
        app_state.last_sync_at = log.finished_at
        app_state.last_sync_status = "error"
        app_state.last_sync_message = str(exc)
        db.commit()
        logger.error("Sync eșuat: %s", exc)
        return log
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        app_state = _get_or_create_app_state(db)
        log = SyncLog(
            started_at=started,
            finished_at=_utcnow(),
            status="error",
            mode="idle",
            message=f"Eroare neașteptată: {exc}",
        )
        db.add(log)
        app_state.last_sync_at = log.finished_at
        app_state.last_sync_status = "error"
        app_state.last_sync_message = log.message
        db.commit()
        logger.exception("Sync eșuat")
        return log


def get_war_with_details(db: Session, war_id: int) -> War | None:
    return db.scalar(
        select(War)
        .options(
            joinedload(War.participations).joinedload(WarParticipation.attacks),
        )
        .where(War.id == war_id)
    )


def player_stats(db: Session, player_tag: str) -> dict[str, Any]:
    player = db.get(Player, player_tag)
    parts = db.scalars(
        select(WarParticipation)
        .options(
            joinedload(WarParticipation.war),
            joinedload(WarParticipation.attacks),
        )
        .where(WarParticipation.player_tag == player_tag)
    ).unique().all()

    classic = [p for p in parts if p.war and p.war.war_type == "classic" and p.war.is_final]
    cwl = [p for p in parts if p.war and p.war.war_type == "cwl" and p.war.is_final]

    return {
        "player": player,
        "participations": sorted(parts, key=lambda p: p.war.end_time or "", reverse=True),
        "classic_wars": len(classic),
        "classic_stars": sum(p.stars_total for p in classic),
        "classic_attacks": sum(p.attacks_used for p in classic),
        "cwl_days": len(cwl),
        "cwl_stars": sum(p.stars_total for p in cwl),
        "cwl_attacks": sum(p.attacks_used for p in cwl),
        "missed_attacks": sum(
            max((p.war.attacks_per_member or 1) - p.attacks_used, 0)
            for p in parts
            if p.war and p.war.is_final and p.participated
        ),
    }
