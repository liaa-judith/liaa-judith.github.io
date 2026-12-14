"""Configuração central — tudo vem de variáveis de ambiente (.env), nunca hardcoded."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "sqlite:///./smartstock.db"
    jwt_secret_key: str = "troque-esta-chave-antes-de-ir-para-producao"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    # Confianca minima pra confirmar uma deteccao por camera automaticamente -
    # abaixo disso, vai pra fila de revisao humana em vez de descontar o
    # estoque direto. Centralizado aqui (nao espalhado pelo codigo) de
    # propósito, pra dar pra ajustar sem mexer em logica.
    camera_confidence_threshold: float = 0.75

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
