from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.models import AppState, CwlSeason, Player, War, WarParticipation

BUCHAREST = ZoneInfo("Europe/Bucharest")


def get_app_state(db: Session) -> AppState:
    state = db.get(AppState, 1)
    if state is None:
        state = AppState(id=1)
        db.add(state)
        db.commit()
        db.refresh(state)
    return state


def load_war(db: Session, war_id: int | None) -> War | None:
    if not war_id:
        return None
    return db.scalar(
        select(War)
        .options(joinedload(War.participations).joinedload(WarParticipation.attacks))
        .where(War.id == war_id)
    )


def list_classic_history(db: Session, limit: int = 50) -> list[War]:
    return list(
        db.scalars(
            select(War)
            .where(War.war_type == "classic", War.is_final.is_(True))
            .order_by(desc(War.end_time), desc(War.id))
            .limit(limit)
        ).all()
    )


def list_cwl_seasons(db: Session, limit: int = 20) -> list[CwlSeason]:
    return list(
        db.scalars(select(CwlSeason).order_by(desc(CwlSeason.id)).limit(limit)).all()
    )


def load_cwl_season(db: Session, season_id: int) -> CwlSeason | None:
    return db.scalar(
        select(CwlSeason)
        .options(
            joinedload(CwlSeason.wars)
            .joinedload(War.participations)
            .joinedload(WarParticipation.attacks)
        )
        .where(CwlSeason.id == season_id)
    )


def cwl_player_rows(season: CwlSeason) -> list[dict[str, Any]]:
    """Agregă stats pe jucător pentru un sezon CWL (similar foii War League)."""
    wars = sorted([w for w in season.wars], key=lambda w: w.cwl_day or 0)
    by_tag: dict[str, dict[str, Any]] = {}

    for war in wars:
        day = war.cwl_day or 0
        for part in war.participations:
            row = by_tag.setdefault(
                part.player_tag,
                {
                    "tag": part.player_tag,
                    "name": part.player_name,
                    "days_played": 0,
                    "attacks": 0,
                    "stars": 0,
                    "days": {i: {"stele": "—", "procent": "—"} for i in range(1, 8)},
                },
            )
            row["name"] = part.player_name
            if war.state == "preparation":
                row["days"][day] = {"stele": "Pregătire", "procent": "—"}
            else:
                row["days_played"] += 1
                if part.attacks_used > 0 and part.attacks:
                    atk = sorted(part.attacks, key=lambda a: a.attack_index)[0]
                    row["attacks"] += 1
                    row["stars"] += atk.stars
                    row["days"][day] = {"stele": atk.stars, "procent": f"{atk.destruction:g}%"}
                else:
                    row["days"][day] = {"stele": "Fără atac", "procent": "—"}

    rows = list(by_tag.values())
    rows.sort(key=lambda r: (-r["stars"], -r["attacks"], r["name"].lower()))
    return rows


def leaderboard(db: Session, limit: int = 15) -> list[dict[str, Any]]:
    parts = db.scalars(
        select(WarParticipation)
        .options(joinedload(WarParticipation.war), joinedload(WarParticipation.attacks))
        .join(War)
        .where(War.is_final.is_(True))
    ).unique().all()

    agg: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"tag": "", "name": "", "stars": 0, "attacks": 0, "wars": 0, "missed": 0, "three_stars": 0}
    )
    for p in parts:
        if not p.war:
            continue
        row = agg[p.player_tag]
        row["tag"] = p.player_tag
        row["name"] = p.player_name
        row["stars"] += p.stars_total
        row["attacks"] += p.attacks_used
        row["wars"] += 1
        row["three_stars"] += sum(1 for a in p.attacks if a.stars == 3)
        expected = p.war.attacks_per_member or 1
        row["missed"] += max(expected - p.attacks_used, 0)

    for row in agg.values():
        row["three_star_rate"] = round(100 * row["three_stars"] / row["attacks"]) if row["attacks"] else 0

    ranked = sorted(agg.values(), key=lambda r: (-r["stars"], -r["attacks"], r["name"].lower()))
    return ranked[:limit]


def roster(db: Session) -> list[Player]:
    return list(db.scalars(select(Player).order_by(Player.name)).all())


def weak_war_attacks(war: War | None) -> list[dict[str, Any]]:
    """Atacuri cu 1 sau 2 stele din war-ul curent (pentru dashboard)."""
    if not war:
        return []
    rows: list[dict[str, Any]] = []
    for part in war.participations:
        for attack in sorted(part.attacks, key=lambda a: a.attack_index):
            if attack.stars < 3:
                rows.append(
                    {
                        "player_tag": part.player_tag,
                        "player_name": part.player_name,
                        "map_position": part.map_position,
                        "attack_index": attack.attack_index,
                        "stars": attack.stars,
                        "destruction": attack.destruction,
                    }
                )
    rows.sort(key=lambda r: (r["stars"], r["map_position"] or 999, r["player_name"].lower()))
    return rows


def format_coc_time(value: str | None) -> str:
    if not value:
        return "—"
    # 20260722T200000.000Z -> ora României
    try:
        raw = value.replace(".000Z", "Z")
        dt = datetime_from_coc(raw)
        return dt.strftime("%d.%m.%Y %H:%M")
    except Exception:  # noqa: BLE001
        return value[:16]


def format_bucharest_time(value: datetime | None) -> str:
    """Formatează un datetime (UTC sau naive) în Europe/Bucharest."""
    if value is None:
        return "—"
    try:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(BUCHAREST).strftime("%d.%m.%Y %H:%M")
    except Exception:  # noqa: BLE001
        return str(value)


def datetime_from_coc(value: str):
    from datetime import datetime

    return datetime.strptime(value, "%Y%m%dT%H%M%S%z").astimezone(BUCHAREST)


def clan_summary(db: Session) -> dict[str, Any]:
    """Indicatori agregați din war-urile clasice finalizate (pentru KPI-urile dashboard-ului)."""
    wars = list(
        db.scalars(
            select(War)
            .where(War.war_type == "classic", War.is_final.is_(True))
            .order_by(War.end_time, War.id)
        ).all()
    )

    total = len(wars)
    wins = sum(1 for w in wars if w.result == "win")
    losses = sum(1 for w in wars if w.result == "lose")
    ties = total - wins - losses

    stars_for = sum(w.clan_stars for w in wars)
    stars_against = sum(w.opponent_stars for w in wars)
    destruction = sum(w.clan_destruction for w in wars)

    attacks_used = sum(w.clan_attacks_used for w in wars)
    attacks_available = sum((w.team_size or 0) * (w.attacks_per_member or 2) for w in wars)
    missed = max(attacks_available - attacks_used, 0)

    # Serie curentă: câte war-uri la rând cu același rezultat, de la cel mai recent
    streak = 0
    streak_type = None
    for war in reversed(wars):
        if war.result not in ("win", "lose"):
            break
        if streak_type is None:
            streak_type = war.result
        if war.result != streak_type:
            break
        streak += 1

    # Delta: rata de victorii pe ultimele 10 war-uri vs cele 10 dinainte
    def _win_rate(sample: list[War]) -> float:
        return (sum(1 for w in sample if w.result == "win") / len(sample) * 100) if sample else 0.0

    recent, previous = wars[-10:], wars[-20:-10]
    win_rate_delta = round(_win_rate(recent) - _win_rate(previous), 1) if previous else 0.0

    return {
        "wars": total,
        "wins": wins,
        "losses": losses,
        "ties": ties,
        "win_rate": round(wins / total * 100, 1) if total else 0.0,
        "win_rate_delta": win_rate_delta,
        "streak": streak,
        "streak_type": streak_type,
        "stars_for": stars_for,
        "stars_against": stars_against,
        "stars_avg": round(stars_for / total, 1) if total else 0.0,
        "star_share": round(stars_for / (stars_for + stars_against) * 100, 1)
        if (stars_for + stars_against)
        else 50.0,
        "destruction_avg": round(destruction / total, 1) if total else 0.0,
        "attacks_used": attacks_used,
        "attacks_available": attacks_available,
        "attack_rate": round(attacks_used / attacks_available * 100, 1) if attacks_available else 0.0,
        "missed": missed,
        # Ultimele 12 war-uri, de la cel mai vechi la cel mai nou (pentru bara de formă)
        "form": [w.result or "tie" for w in wars[-12:]],
    }


def format_iso_time(value: str | None) -> str:
    """20260722T200000.000Z -> 2026-07-22T20:00:00Z (pentru countdown în browser)."""
    if not value:
        return ""
    try:
        raw = value.replace(".000Z", "Z")
        dt = datetime.strptime(raw, "%Y%m%dT%H%M%S%z")
        return dt.isoformat()
    except Exception:  # noqa: BLE001
        return ""
