"""Deteccao por camera (CAMERA_REAL) e fila de revisao humana pra deteccoes
com confianca baixa - ver services/deteccao_camera_service.py pra explicacao
de como a confianca e calculada hoje (provisorio) vs. no futuro (YOLOv8)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import exigir_papeis, obter_usuario_atual
from app.models.enums import FonteDeteccao, PapelUsuario, StatusRevisao
from app.models.models import Prateleira, RevisaoDeteccao, SessaoCompra, Usuario
from app.schemas.schemas import DeteccaoCameraPedido, DeteccaoCameraResposta, RevisaoDeteccaoResposta
from app.services.deteccao_camera_service import ProdutoSemReferenciaError, processar_deteccao_camera
from app.services.idempotencia_service import eh_primeira_vez
from app.services.sessao_service import registrar_deteccao

router = APIRouter(tags=["deteccao-camera"])


def _buscar_prateleira(db: Session, empresa_id: int, prateleira_id: int) -> Prateleira:
    prateleira = db.scalar(
        select(Prateleira)
        .options(selectinload(Prateleira.produto))
        .where(Prateleira.id == prateleira_id, Prateleira.empresa_id == empresa_id)
    )
    if not prateleira:
        raise HTTPException(status_code=404, detail="Prateleira não encontrada.")
    return prateleira


def _buscar_sessao(db: Session, empresa_id: int, sessao_id: int) -> SessaoCompra:
    sessao = db.scalar(select(SessaoCompra).where(SessaoCompra.id == sessao_id, SessaoCompra.empresa_id == empresa_id))
    if not sessao:
        raise HTTPException(status_code=404, detail="Sessão não encontrada.")
    return sessao


@router.post("/api/v1/shelves/{prateleira_id}/deteccao-camera", response_model=DeteccaoCameraResposta)
def detectar_por_camera(
    prateleira_id: int,
    pedido: DeteccaoCameraPedido,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO, PapelUsuario.OPERADOR)),
) -> DeteccaoCameraResposta:
    prateleira = _buscar_prateleira(db, usuario.empresa_id, prateleira_id)
    sessao = _buscar_sessao(db, usuario.empresa_id, pedido.sessao_id)

    if not eh_primeira_vez(db, usuario.empresa_id, pedido.chave_idempotencia):
        raise HTTPException(status_code=409, detail="Essa deteccao ja foi processada (chave repetida).")

    try:
        confianca, resultado_status, revisao = processar_deteccao_camera(
            db, usuario.empresa_id, sessao, prateleira, prateleira.produto,
            pedido.tipo, pedido.quantidade, pedido.imagem_base64,
        )
    except ProdutoSemReferenciaError as erro:
        raise HTTPException(status_code=400, detail=str(erro)) from erro
    except Exception as erro:
        raise HTTPException(status_code=400, detail=f"Não foi possível processar a imagem: {erro}") from erro

    db.commit()
    return DeteccaoCameraResposta(
        produto_id=prateleira.produto.id,
        nome=prateleira.produto.nome,
        confianca=confianca,
        status=resultado_status,
        revisao_id=revisao.id if revisao else None,
    )


@router.get("/api/v1/revisoes", response_model=list[RevisaoDeteccaoResposta])
def listar_revisoes(
    apenas_pendentes: bool = True,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(obter_usuario_atual),
) -> list[RevisaoDeteccao]:
    query = (
        select(RevisaoDeteccao)
        .options(selectinload(RevisaoDeteccao.produto))
        .where(RevisaoDeteccao.empresa_id == usuario.empresa_id)
        .order_by(RevisaoDeteccao.criado_em.desc())
    )
    if apenas_pendentes:
        query = query.where(RevisaoDeteccao.status == StatusRevisao.PENDENTE)
    return list(db.scalars(query))


def _buscar_revisao(db: Session, empresa_id: int, revisao_id: int) -> RevisaoDeteccao:
    revisao = db.scalar(
        select(RevisaoDeteccao)
        .options(selectinload(RevisaoDeteccao.produto))
        .where(RevisaoDeteccao.id == revisao_id, RevisaoDeteccao.empresa_id == empresa_id)
    )
    if not revisao:
        raise HTTPException(status_code=404, detail="Revisão não encontrada.")
    if revisao.status != StatusRevisao.PENDENTE:
        raise HTTPException(status_code=400, detail="Essa revisão já foi resolvida.")
    return revisao


@router.post("/api/v1/revisoes/{revisao_id}/confirmar", response_model=RevisaoDeteccaoResposta)
def confirmar_revisao(
    revisao_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO, PapelUsuario.OPERADOR)),
) -> RevisaoDeteccao:
    revisao = _buscar_revisao(db, usuario.empresa_id, revisao_id)
    sessao = _buscar_sessao(db, usuario.empresa_id, revisao.sessao_id)

    registrar_deteccao(
        db, sessao, revisao.produto, revisao.quantidade, revisao.tipo, FonteDeteccao.CAMERA_REAL,
        observacao=f"Confirmado manualmente (confianca original: {revisao.confianca:.2f})",
    )
    revisao.status = StatusRevisao.CONFIRMADA
    revisao.resolvido_em = datetime.now(timezone.utc)
    db.commit()
    db.refresh(revisao)
    return revisao


@router.post("/api/v1/revisoes/{revisao_id}/rejeitar", response_model=RevisaoDeteccaoResposta)
def rejeitar_revisao(
    revisao_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO, PapelUsuario.OPERADOR)),
) -> RevisaoDeteccao:
    revisao = _buscar_revisao(db, usuario.empresa_id, revisao_id)
    revisao.status = StatusRevisao.REJEITADA
    revisao.resolvido_em = datetime.now(timezone.utc)
    db.commit()
    db.refresh(revisao)
    return revisao
