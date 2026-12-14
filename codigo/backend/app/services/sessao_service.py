"""Regras da cesta virtual — mantém estoque, sessão e eventos sempre coerentes
entre si, seja a origem da detecção simulada ou (no futuro) uma câmera real.
"""

from __future__ import annotations

import secrets
import string
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import FonteDeteccao, StatusSessao, TipoEventoDeteccao
from app.models.models import EventoDeteccao, ItemCesta, Produto, SessaoCompra

ALFABETO_CODIGO = string.ascii_uppercase + string.digits


def gerar_codigo_sessao(db: Session) -> str:
    while True:
        codigo = "SS-" + "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(6))
        if not db.scalar(select(SessaoCompra).where(SessaoCompra.codigo == codigo)):
            return codigo


def obter_ou_criar_item(db: Session, sessao_id: int, produto_id: int) -> ItemCesta:
    item = db.scalar(
        select(ItemCesta).where(ItemCesta.sessao_id == sessao_id, ItemCesta.produto_id == produto_id)
    )
    if item is None:
        item = ItemCesta(sessao_id=sessao_id, produto_id=produto_id, quantidade_detectada=0)
        db.add(item)
        db.flush()
    return item


def registrar_deteccao(
    db: Session,
    sessao: SessaoCompra,
    produto: Produto,
    quantidade: int,
    tipo: TipoEventoDeteccao,
    fonte: FonteDeteccao,
    observacao: str | None = None,
) -> EventoDeteccao:
    if sessao.status != StatusSessao.EM_ANDAMENTO:
        raise HTTPException(status_code=400, detail="Essa sessão já foi encerrada.")
    if quantidade <= 0:
        raise HTTPException(status_code=400, detail="Quantidade precisa ser maior que zero.")

    item = obter_ou_criar_item(db, sessao.id, produto.id)

    if tipo == TipoEventoDeteccao.RETIRADA:
        if produto.quantidade_estoque < quantidade:
            raise HTTPException(
                status_code=400,
                detail=f"Estoque insuficiente de {produto.nome} (disponível: {produto.quantidade_estoque}).",
            )
        produto.quantidade_estoque -= quantidade
        item.quantidade_detectada += quantidade
    else:
        # Devolução não pode "devolver" mais do que o que essa sessão detectou.
        devolvido = min(quantidade, item.quantidade_detectada)
        if devolvido <= 0:
            raise HTTPException(status_code=400, detail="Não há unidades detectadas desse produto para devolver.")
        item.quantidade_detectada -= devolvido
        produto.quantidade_estoque += devolvido
        quantidade = devolvido

    evento = EventoDeteccao(
        sessao_id=sessao.id, produto_id=produto.id, tipo=tipo, quantidade=quantidade, fonte=fonte,
        observacao=observacao,
    )
    db.add(evento)
    return evento


def pagar_sessao(db: Session, sessao: SessaoCompra, pagamentos: dict[int, int]) -> list[dict]:
    """Registra o que foi realmente pago, reconcilia o estoque com a
    quantidade paga (não com a detectada) e devolve as divergências
    encontradas — nunca esconde uma diferença, só reporta (Marco 1, Seção 10).
    """
    if sessao.status != StatusSessao.EM_ANDAMENTO:
        raise HTTPException(status_code=400, detail="Essa sessão já foi encerrada.")

    divergencias: list[dict] = []
    valor_total = 0.0
    for item in sessao.itens:
        quantidade_paga = pagamentos.get(item.produto_id, 0)
        item.quantidade_paga = quantidade_paga
        valor_total += quantidade_paga * item.produto.preco

        # A diferença entre o que foi "reservado" na retirada e o que foi
        # realmente pago volta (ou sai) do estoque agora, na hora de fechar.
        ajuste = item.quantidade_detectada - quantidade_paga
        item.produto.quantidade_estoque += ajuste

        if quantidade_paga != item.quantidade_detectada:
            divergencias.append(
                {
                    "produto_id": item.produto_id,
                    "produto_nome": item.produto.nome,
                    "quantidade_detectada": item.quantidade_detectada,
                    "quantidade_paga": quantidade_paga,
                }
            )

    sessao.valor_total = valor_total
    sessao.status = StatusSessao.PAGA
    sessao.pago_em = datetime.now(timezone.utc)
    return divergencias


def cancelar_sessao(db: Session, sessao: SessaoCompra) -> None:
    """Cliente saiu sem comprar — devolve ao estoque tudo que tinha sido
    reservado pelas detecções dessa sessão."""
    if sessao.status != StatusSessao.EM_ANDAMENTO:
        raise HTTPException(status_code=400, detail="Essa sessão já foi encerrada.")
    for item in sessao.itens:
        item.produto.quantidade_estoque += item.quantidade_detectada
    sessao.status = StatusSessao.CANCELADA
