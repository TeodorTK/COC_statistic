from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)

BASE_URL = "https://api.clashofclans.com/v1"


class CocApiError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        self.message = message
        super().__init__(f"CoC API {status_code}: {message}")


class CocClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.headers = {"Authorization": f"Bearer {settings.coc_api_key}"}
        self.clan_tag = settings.clan_tag_encoded
        self.clan_tag_plain = settings.clan_tag_normalized

    def _get(self, path: str) -> dict[str, Any] | None:
        url = f"{BASE_URL}{path}"
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(url, headers=self.headers)
        except httpx.HTTPError as exc:
            raise CocApiError(0, f"Eroare de rețea: {exc}") from exc

        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise CocApiError(response.status_code, response.text[:500])
        return response.json()

    def get_clan_members(self) -> list[dict[str, Any]]:
        data = self._get(f"/clans/{self.clan_tag}/members")
        if not data:
            return []
        return data.get("items", [])

    def get_current_war(self) -> dict[str, Any] | None:
        return self._get(f"/clans/{self.clan_tag}/currentwar")

    def get_cwl_group(self) -> dict[str, Any] | None:
        return self._get(f"/clans/{self.clan_tag}/currentwar/leaguegroup")

    def get_cwl_war(self, war_tag: str) -> dict[str, Any] | None:
        encoded = war_tag.replace("#", "%23")
        return self._get(f"/clanwarleagues/wars/{encoded}")
