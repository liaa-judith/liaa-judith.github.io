"""Protecao contra evento duplicado (duplo clique, retry de rede) - ver
models.ChaveIdempotencia. Sem isso, reenviar a mesma acao descontaria o
estoque de novo."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.models import ChaveIdempotencia


def eh_primeira_vez(db: Session, empresa_id: int, chave: str | None) -> bool:
    """Sem chave enviada, nao ha como verificar duplicidade - deixa passar
    (compatibilidade com quem ainda nao envia chave). Com chave repetida pra
    essa empresa, barra."""
    if not chave:
        return True
    try:
        db.add(ChaveIdempotencia(empresa_id=empresa_id, chave=chave))
        db.flush()
        return True
    except IntegrityError:
        db.rollback()
        return False
