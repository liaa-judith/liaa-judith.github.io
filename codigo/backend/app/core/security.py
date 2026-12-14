"""Hash de senha (bcrypt) e emissão/validação de JWT."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings


def hash_senha(senha_texto_puro: str) -> str:
    return bcrypt.hashpw(senha_texto_puro.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verificar_senha(senha_texto_puro: str, senha_hash: str) -> bool:
    return bcrypt.checkpw(senha_texto_puro.encode("utf-8"), senha_hash.encode("utf-8"))


def criar_token_acesso(usuario_id: int, papel: str) -> str:
    expira_em = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {"sub": str(usuario_id), "papel": papel, "exp": expira_em}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decodificar_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return None
