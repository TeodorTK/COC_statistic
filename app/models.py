from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Player(Base):
    __tablename__ = "players"

    tag: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    town_hall_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    participations: Mapped[list[WarParticipation]] = relationship(back_populates="player")


class CwlSeason(Base):
    __tablename__ = "cwl_seasons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    season_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    season: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    wars: Mapped[list[War]] = relationship(back_populates="cwl_season")


class War(Base):
    __tablename__ = "wars"
    __table_args__ = (UniqueConstraint("unique_key", name="uq_war_unique_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    unique_key: Mapped[str] = mapped_column(String(128), nullable=False)
    war_type: Mapped[str] = mapped_column(String(20), nullable=False)  # classic | cwl
    state: Mapped[str] = mapped_column(String(32), nullable=False)
    opponent_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    opponent_tag: Mapped[str | None] = mapped_column(String(20), nullable=True)
    team_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attacks_per_member: Mapped[int | None] = mapped_column(Integer, nullable=True)
    preparation_start: Mapped[str | None] = mapped_column(String(40), nullable=True)
    start_time: Mapped[str | None] = mapped_column(String(40), nullable=True)
    end_time: Mapped[str | None] = mapped_column(String(40), nullable=True)
    clan_stars: Mapped[int] = mapped_column(Integer, default=0)
    clan_destruction: Mapped[float] = mapped_column(Float, default=0.0)
    clan_attacks_used: Mapped[int] = mapped_column(Integer, default=0)
    opponent_stars: Mapped[int] = mapped_column(Integer, default=0)
    opponent_destruction: Mapped[float] = mapped_column(Float, default=0.0)
    result: Mapped[str | None] = mapped_column(String(20), nullable=True)  # win | lose | tie | None
    is_final: Mapped[bool] = mapped_column(Boolean, default=False)
    cwl_season_id: Mapped[int | None] = mapped_column(ForeignKey("cwl_seasons.id"), nullable=True)
    cwl_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cwl_war_tag: Mapped[str | None] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    cwl_season: Mapped[CwlSeason | None] = relationship(back_populates="wars")
    participations: Mapped[list[WarParticipation]] = relationship(
        back_populates="war", cascade="all, delete-orphan"
    )


class WarParticipation(Base):
    __tablename__ = "war_participations"
    __table_args__ = (UniqueConstraint("war_id", "player_tag", name="uq_war_player"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    war_id: Mapped[int] = mapped_column(ForeignKey("wars.id", ondelete="CASCADE"), nullable=False)
    player_tag: Mapped[str] = mapped_column(ForeignKey("players.tag"), nullable=False)
    player_name: Mapped[str] = mapped_column(String(100), nullable=False)
    town_hall_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    map_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    participated: Mapped[bool] = mapped_column(Boolean, default=True)
    attacks_used: Mapped[int] = mapped_column(Integer, default=0)
    stars_total: Mapped[int] = mapped_column(Integer, default=0)
    destruction_total: Mapped[float] = mapped_column(Float, default=0.0)

    war: Mapped[War] = relationship(back_populates="participations")
    player: Mapped[Player] = relationship(back_populates="participations")
    attacks: Mapped[list[WarAttack]] = relationship(
        back_populates="participation", cascade="all, delete-orphan"
    )


class WarAttack(Base):
    __tablename__ = "war_attacks"
    __table_args__ = (UniqueConstraint("participation_id", "attack_index", name="uq_attack_index"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    participation_id: Mapped[int] = mapped_column(
        ForeignKey("war_participations.id", ondelete="CASCADE"), nullable=False
    )
    attack_index: Mapped[int] = mapped_column(Integer, nullable=False)  # 1 or 2 for classic, 1 for CWL
    stars: Mapped[int] = mapped_column(Integer, default=0)
    destruction: Mapped[float] = mapped_column(Float, default=0.0)
    defender_tag: Mapped[str | None] = mapped_column(String(20), nullable=True)
    order: Mapped[int | None] = mapped_column(Integer, nullable=True)

    participation: Mapped[WarParticipation] = relationship(back_populates="attacks")


class AppState(Base):
    """Stare curentă a aplicației (un singur rând, id=1)."""

    __tablename__ = "app_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    active_mode: Mapped[str] = mapped_column(String(20), default="idle")  # war | cwl | idle
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_status: Mapped[str] = mapped_column(String(20), default="never")
    last_sync_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    current_war_id: Mapped[int | None] = mapped_column(ForeignKey("wars.id"), nullable=True)
    current_cwl_season_id: Mapped[int | None] = mapped_column(ForeignKey("cwl_seasons.id"), nullable=True)


class SyncLog(Base):
    __tablename__ = "sync_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
