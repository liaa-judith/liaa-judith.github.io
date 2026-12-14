"""Sessão de compra — a "cesta virtual" do cliente. Os eventos de detecção
aqui são sempre simulados (fonte=SIMULADO) até existir uma câmera real
integrada (ver services/sessao_service.py e Seção 16 do Marco 1)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import exigir_papeis, obter_usuario_atual
from app.models.enums import PapelUsuario, StatusSessao
from app.models.models import ItemCesta, Produto, SessaoCompra, Usuario
from app.schemas.schemas import DetectarPedido, PagarPedido, ResultadoPagamento, SessaoResposta
from app.services.idempotencia_service import eh_primeira_vez
from app.services.sessao_service import cancelar_sessao, gerar_codigo_sessao, pagar_sessao, registrar_deteccao

router = APIRouter(prefix="/api/v1/sessions", tags=["sessoes"])


def _com_relacoes():
    return select(SessaoCompra).options(
        selectinload(SessaoCompra.itens).selectinload(ItemCesta.produto),
        selectinload(SessaoCompra.eventos),
    )


def _buscar(db: Session, empresa_id: int, sessao_id: int) -> SessaoCompra:
    sessao = db.scalar(_com_relacoes().where(SessaoCompra.id == sessao_id, SessaoCompra.empresa_id == empresa_id))
    if not sessao:
        raise HTTPException(status_code=404, detail="Sessão não encontrada.")
    return sessao


@router.post("", response_model=SessaoResposta, status_code=status.HTTP_201_CREATED)
def iniciar_sessao(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO, PapelUsuario.OPERADOR)),
) -> SessaoCompra:
    """Cliente entra na loja — abre uma nova sessão de compra."""
    sessao = SessaoCompra(codigo=gerar_codigo_sessao(db), empresa_id=usuario.empresa_id)
    db.add(sessao)
    db.commit()
    return _buscar(db, usuario.empresa_id, sessao.id)


@router.get("", response_model=list[SessaoResposta])
def listar_sessoes(
    apenas_em_andamento: bool = False,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(obter_usuario_atual),
) -> list[SessaoCompra]:
    query = _com_relacoes().where(SessaoCompra.empresa_id == usuario.empresa_id).order_by(SessaoCompra.created_at.desc())
    if apenas_em_andamento:
        query = query.where(SessaoCompra.status == StatusSessao.EM_ANDAMENTO)
    return list(db.scalars(query))


@router.get("/{sessao_id}", response_model=SessaoResposta)
def obter_sessao(
    sessao_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(obter_usuario_atual)
) -> SessaoCompra:
    return _buscar(db, usuario.empresa_id, sessao_id)


@router.post("/{sessao_id}/detect", response_model=SessaoResposta)
def simular_deteccao(
    sessao_id: int,
    pedido: DetectarPedido,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO, PapelUsuario.OPERADOR)),
) -> SessaoCompra:
    """No lugar da câmera + IA reais, esse endpoint representa o evento que
    elas gerariam — no painel, o botão "Simular detecção" chama exatamente
    isto (mesma ideia do "Simular GPS" do FLUVIAL TRACK)."""
    sessao = _buscar(db, usuario.empresa_id, sessao_id)
    if not eh_primeira_vez(db, usuario.empresa_id, pedido.chave_idempotencia):
        return sessao  # mesma acao ja processada antes (duplo clique/retry) - nao desconta de novo
    produto = db.scalar(select(Produto).where(Produto.id == pedido.produto_id, Produto.empresa_id == usuario.empresa_id))
    if not produto:
        raise HTTPException(status_code=404, detail="Produto não encontrado.")
    registrar_deteccao(db, sessao, produto, pedido.quantidade, pedido.tipo, pedido.fonte)
    db.commit()
    return _buscar(db, usuario.empresa_id, sessao_id)


@router.post("/{sessao_id}/pay", response_model=ResultadoPagamento)
def pagar(
    sessao_id: int,
    pedido: PagarPedido,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO, PapelUsuario.OPERADOR)),
) -> ResultadoPagamento:
    sessao = _buscar(db, usuario.empresa_id, sessao_id)
    pagamentos = {item.produto_id: item.quantidade_paga for item in pedido.itens}
    divergencias = pagar_sessao(db, sessao, pagamentos)
    db.commit()
    return ResultadoPagamento(sessao=_buscar(db, usuario.empresa_id, sessao_id), divergencias=divergencias)


@router.post("/{sessao_id}/cancel", response_model=SessaoResposta)
def cancelar(
    sessao_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO, PapelUsuario.OPERADOR)),
) -> SessaoCompra:
    sessao = _buscar(db, usuario.empresa_id, sessao_id)
    cancelar_sessao(db, sessao)
    db.commit()
    return _buscar(db, usuario.empresa_id, sessao_id)
