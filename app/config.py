from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    coc_api_key: str = ""
    clan_tag: str = "#C9G98LUR"
    sync_interval_minutes: int = 30
    database_url: str = "sqlite:///./data/coc_stats.db"
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    @property
    def clan_tag_encoded(self) -> str:
        tag = self.clan_tag.strip()
        if not tag.startswith("#"):
            tag = f"#{tag}"
        return tag.replace("#", "%23")

    @property
    def clan_tag_normalized(self) -> str:
        tag = self.clan_tag.strip().upper()
        if not tag.startswith("#"):
            tag = f"#{tag}"
        return tag


@lru_cache
def get_settings() -> Settings:
    return Settings()
