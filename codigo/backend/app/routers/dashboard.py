from __future__ import annotations

from datetime import datetime, time, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import exigir_papeis
from app.models.enums import PapelUsuario, StatusSessao
from app.models.models import ItemCesta, Produto, SessaoCompra, Usuario
from app.schemas.schemas import DashboardResposta, ProdutoEmBaixaResposta

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardResposta)
def obter_dashboard(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO)),
) -> DashboardResposta:
    hoje_inicio = datetime.combine(datetime.now(timezone.utc).date(), time.min, tzinfo=timezone.utc)

    sessoes_em_andamento = db.scalar(
        select(func.count()).select_from(SessaoCompra).where(
            SessaoCompra.status == StatusSessao.EM_ANDAMENTO, SessaoCompra.empresa_id == usuario.empresa_id
        )
    ) or 0
    sessoes_pagas_hoje = list(
        db.scalars(
            select(SessaoCompra).where(
                SessaoCompra.status == StatusSessao.PAGA,
                SessaoCompra.pago_em >= hoje_inicio,
                SessaoCompra.empresa_id == usuario.empresa_id,
            )
        )
    )
    faturamento_hoje = sum(s.valor_total or 0.0 for s in sessoes_pagas_hoje)

    divergencias_hoje = 0
    for sessao in sessoes_pagas_hoje:
        itens = db.scalars(select(ItemCesta).where(ItemCesta.sessao_id == sessao.id))
        divergencias_hoje += sum(1 for item in itens if item.quantidade_paga != item.quantidade_detectada)

    produtos_em_baixa = [
        ProdutoEmBaixaResposta(produto_id=p.id, nome=p.nome, quantidade_estoque=p.quantidade_estoque, estoque_minimo=p.estoque_minimo)
        for p in db.scalars(
            select(Produto).where(
                Produto.quantidade_estoque <= Produto.estoque_minimo,
                Produto.ativo.is_(True),
                Produto.empresa_id == usuario.empresa_id,
            )
        )
    ]

    return DashboardResposta(
        sessoes_em_andamento=sessoes_em_andamento,
        sessoes_pagas_hoje=len(sessoes_pagas_hoje),
        faturamento_hoje=round(faturamento_hoje, 2),
        divergencias_hoje=divergencias_hoje,
        produtos_em_baixa=produtos_em_baixa,
    )
