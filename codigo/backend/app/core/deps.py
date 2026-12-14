"""Dependências de autenticação e controle de acesso por papel (RBAC)."""

from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decodificar_token
from app.models.enums import PapelUsuario
from app.models.models import Usuario

bearer_scheme = HTTPBearer(auto_error=False)


def obter_usuario_atual(
    credenciais: HTTPAuthorizationCredentials | None = Depends(bearer_scheme), db: Session = Depends(get_db)
) -> Usuario:
    erro_credenciais = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciais inválidas ou ausentes.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not credenciais:
        raise erro_credenciais
    payload = decodificar_token(credenciais.credentials)
    if not payload:
        raise erro_credenciais
    usuario = db.get(Usuario, int(payload["sub"]))
    if not usuario or not usuario.ativo:
        raise erro_credenciais
    return usuario


def exigir_papeis(*papeis_permitidos: PapelUsuario):
    def verificar(usuario: Usuario = Depends(obter_usuario_atual)) -> Usuario:
        if usuario.papel == PapelUsuario.ADMIN:
            return usuario
        if usuario.papel not in papeis_permitidos:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Seu papel ({usuario.papel.value}) não tem permissão para esta ação.",
            )
        return usuario

    return verificar
