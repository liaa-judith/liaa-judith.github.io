"""Sensor de peso na prateleira — no lugar de uma célula de carga real, o
endpoint de leitura representa exatamente o que ela enviaria (mesma ideia do
"Simular detecção" em sessoes.py, agora na prateleira em vez da cesta)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import exigir_papeis, obter_usuario_atual
from app.models.enums import PapelUsuario
from app.models.models import Prateleira, Produto, Usuario
from app.schemas.schemas import (
    LeituraSensorPedido,
    LeituraSensorResposta,
    PrateleiraAtualizacaoPedido,
    PrateleiraPedido,
    PrateleiraResposta,
)
from app.services.idempotencia_service import eh_primeira_vez
from app.services.prateleira_service import registrar_leitura

router = APIRouter(prefix="/api/v1/shelves", tags=["prateleiras"])


def _com_produto():
    return select(Prateleira).options(selectinload(Prateleira.produto))


def _buscar(db: Session, empresa_id: int, prateleira_id: int) -> Prateleira:
    prateleira = db.scalar(_com_produto().where(Prateleira.id == prateleira_id, Prateleira.empresa_id == empresa_id))
    if not prateleira:
        raise HTTPException(status_code=404, detail="Prateleira não encontrada.")
    return prateleira


@router.post("", response_model=PrateleiraResposta, status_code=status.HTTP_201_CREATED)
def criar_prateleira(
    pedido: PrateleiraPedido,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO)),
) -> Prateleira:
    produto = db.scalar(select(Produto).where(Produto.id == pedido.produto_id, Produto.empresa_id == usuario.empresa_id))
    if not produto:
        raise HTTPException(status_code=404, detail="Produto não encontrado.")
    prateleira = Prateleira(
        nome=pedido.nome, produto_id=pedido.produto_id, peso_atual_g=pedido.peso_atual_g, empresa_id=usuario.empresa_id
    )
    db.add(prateleira)
    db.commit()
    return _buscar(db, usuario.empresa_id, prateleira.id)


@router.get("", response_model=list[PrateleiraResposta])
def listar_prateleiras(
    db: Session = Depends(get_db), usuario: Usuario = Depends(obter_usuario_atual)
) -> list[Prateleira]:
    return list(db.scalars(_com_produto().where(Prateleira.empresa_id == usuario.empresa_id).order_by(Prateleira.nome)))


@router.patch("/{prateleira_id}", response_model=PrateleiraResposta)
def atualizar_prateleira(
    prateleira_id: int,
    pedido: PrateleiraAtualizacaoPedido,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO)),
) -> Prateleira:
    prateleira = _buscar(db, usuario.empresa_id, prateleira_id)
    for campo, valor in pedido.model_dump(exclude_unset=True).items():
        setattr(prateleira, campo, valor)
    db.commit()
    return _buscar(db, usuario.empresa_id, prateleira_id)


@router.delete("/{prateleira_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def excluir_prateleira(
    prateleira_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO)),
) -> None:
    prateleira = _buscar(db, usuario.empresa_id, prateleira_id)
    db.delete(prateleira)
    db.commit()


@router.post("/{prateleira_id}/reading", response_model=LeituraSensorResposta)
def simular_leitura(
    prateleira_id: int,
    pedido: LeituraSensorPedido,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO, PapelUsuario.OPERADOR)),
) -> LeituraSensorResposta:
    prateleira = _buscar(db, usuario.empresa_id, prateleira_id)
    if not eh_primeira_vez(db, usuario.empresa_id, pedido.chave_idempotencia):
        return LeituraSensorResposta(prateleira=prateleira, evento=None, aviso="Leitura repetida ignorada (ja processada).")
    evento, aviso = registrar_leitura(db, prateleira, pedido.peso_atual_g)
    db.commit()
    return LeituraSensorResposta(prateleira=_buscar(db, usuario.empresa_id, prateleira_id), evento=evento, aviso=aviso)
