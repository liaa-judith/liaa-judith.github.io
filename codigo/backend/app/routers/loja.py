"""Tela do cliente ("pegou, levou"): o cliente entra na loja, ve a cesta se
atualizando e paga. Sem login — quem identifica a sessao e o codigo temporario
(SS-XXXXXX), nunca o rosto (Marco 1, Secao 16). Os eventos de retirada e
devolucao continuam vindo da camera/IA (ou do simulador), nao do cliente: aqui
o cliente so CONSULTA a cesta e CONFIRMA o pagamento do que foi detectado.

Pagamento: no prototipo e simulado (nao ha gateway). Quem paga confirma
exatamente a quantidade detectada; divergencias so aparecem no fluxo do caixa
do proprietario (POST /sessions/{id}/pay).
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models.enums import StatusSessao
from app.models.models import Empresa, ItemCesta, SessaoCompra
from app.services.sessao_service import cancelar_sessao, gerar_codigo_sessao, pagar_sessao

router = APIRouter(prefix="/api/v1/loja", tags=["loja-cliente"])


class ItemCestaCliente(BaseModel):
    produto_id: int
    nome: str
    preco: float
    quantidade: int
    subtotal: float


class EventoCliente(BaseModel):
    tipo: str
    produto_nome: str
    quantidade: int
    data_hora: datetime


class CestaCliente(BaseModel):
    codigo: str
    status: StatusSessao
    loja: str
    itens: list[ItemCestaCliente]
    total: float
    total_unidades: int
    eventos_recentes: list[EventoCliente]
    pago_em: datetime | None


class EntrarPedido(BaseModel):
    empresa_id: int


def _buscar_por_codigo(db: Session, codigo: str) -> SessaoCompra:
    sessao = db.scalar(
        select(SessaoCompra)
        .options(selectinload(SessaoCompra.itens).selectinload(ItemCesta.produto), selectinload(SessaoCompra.eventos))
        .where(SessaoCompra.codigo == codigo.strip().upper())
    )
    if not sessao:
        raise HTTPException(status_code=404, detail="Código de compra não encontrado.")
    return sessao


def _montar(db: Session, sessao: SessaoCompra) -> CestaCliente:
    empresa = db.get(Empresa, sessao.empresa_id)
    produtos_por_id = {item.produto_id: item.produto for item in sessao.itens}
    itens = []
    for item in sessao.itens:
        # Depois de paga, vale o que foi pago; antes, o que a camera detectou.
        quantidade = item.quantidade_paga if sessao.status == StatusSessao.PAGA and item.quantidade_paga is not None else item.quantidade_detectada
        if quantidade <= 0:
            continue
        itens.append(
            ItemCestaCliente(
                produto_id=item.produto_id, nome=item.produto.nome, preco=item.produto.preco,
                quantidade=quantidade, subtotal=round(quantidade * item.produto.preco, 2),
            )
        )
    recentes = [
        EventoCliente(
            tipo=evento.tipo.value, produto_nome=produtos_por_id[evento.produto_id].nome if evento.produto_id in produtos_por_id else "Produto",
            quantidade=evento.quantidade, data_hora=evento.data_hora,
        )
        for evento in sessao.eventos[-8:]
    ][::-1]
    return CestaCliente(
        codigo=sessao.codigo, status=sessao.status, loja=empresa.nome if empresa else "Loja",
        itens=itens, total=round(sum(i.subtotal for i in itens), 2),
        total_unidades=sum(i.quantidade for i in itens), eventos_recentes=recentes, pago_em=sessao.pago_em,
    )


@router.post("/entrar", response_model=CestaCliente, status_code=status.HTTP_201_CREATED)
def entrar_na_loja(pedido: EntrarPedido, db: Session = Depends(get_db)) -> CestaCliente:
    """Catraca/QR da porta: abre a sessao de compra do cliente que acabou de entrar."""
    if not db.get(Empresa, pedido.empresa_id):
        raise HTTPException(status_code=404, detail="Loja não encontrada.")
    sessao = SessaoCompra(codigo=gerar_codigo_sessao(db), empresa_id=pedido.empresa_id)
    db.add(sessao)
    db.commit()
    return _montar(db, _buscar_por_codigo(db, sessao.codigo))


@router.get("/sessao/{codigo}", response_model=CestaCliente)
def ver_cesta(codigo: str, db: Session = Depends(get_db)) -> CestaCliente:
    return _montar(db, _buscar_por_codigo(db, codigo))


@router.post("/sessao/{codigo}/pagar", response_model=CestaCliente)
def pagar_cesta(codigo: str, db: Session = Depends(get_db)) -> CestaCliente:
    """Pagamento simulado: confirma exatamente o que a camera detectou."""
    sessao = _buscar_por_codigo(db, codigo)
    pagamentos = {item.produto_id: item.quantidade_detectada for item in sessao.itens}
    pagar_sessao(db, sessao, pagamentos)
    db.commit()
    return _montar(db, _buscar_por_codigo(db, codigo))


@router.post("/sessao/{codigo}/sair", response_model=CestaCliente)
def sair_sem_comprar(codigo: str, db: Session = Depends(get_db)) -> CestaCliente:
    """Cliente desiste: tudo que estava reservado volta ao estoque."""
    sessao = _buscar_por_codigo(db, codigo)
    cancelar_sessao(db, sessao)
    db.commit()
    return _montar(db, _buscar_por_codigo(db, codigo))
