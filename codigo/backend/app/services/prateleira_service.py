"""Sensor de peso na prateleira — cada leitura vira um delta de peso que é
convertido em unidades e alimenta o mesmo fluxo de detecção da cesta virtual
(ver sessao_service.registrar_deteccao). Uma leitura nunca falha: se não dá
pra atribuir a unidade detectada a uma sessão, isso volta como aviso, nunca
é escondido (mesmo princípio do pagamento — Seção 10 do Marco 1)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import FonteDeteccao, StatusSessao, TipoEventoDeteccao
from app.models.models import EventoDeteccao, Prateleira, SessaoCompra
from app.services.sessao_service import registrar_deteccao


def registrar_leitura(db: Session, prateleira: Prateleira, peso_novo_g: float) -> tuple[EventoDeteccao | None, str | None]:
    """Atualiza o peso da prateleira e, se a variação corresponder a uma ou
    mais unidades inteiras, registra a retirada/devolução na única sessão em
    andamento. Retorna (evento, aviso) — só um dos dois é preenchido."""
    produto = prateleira.produto
    peso_anterior_g = prateleira.peso_atual_g
    prateleira.peso_atual_g = peso_novo_g

    if not produto.peso_unitario_g or produto.peso_unitario_g <= 0:
        return None, f"{produto.nome} não tem peso unitário cadastrado — não dá pra converter peso em unidades."

    delta_g = peso_anterior_g - peso_novo_g
    unidades = round(abs(delta_g) / produto.peso_unitario_g)
    if unidades == 0:
        return None, None

    tipo = TipoEventoDeteccao.RETIRADA if delta_g > 0 else TipoEventoDeteccao.DEVOLUCAO

    sessoes_ativas = list(
        db.scalars(
            select(SessaoCompra).where(
                SessaoCompra.status == StatusSessao.EM_ANDAMENTO,
                SessaoCompra.empresa_id == prateleira.empresa_id,
            )
        )
    )
    if len(sessoes_ativas) != 1:
        return None, (
            f"Sensor detectou {unidades} unidade(s) de {produto.nome}, mas há "
            f"{len(sessoes_ativas)} sessão(ões) em andamento — não dá pra saber de quem "
            "é a cesta. Registre manualmente."
        )

    evento = registrar_deteccao(
        db, sessoes_ativas[0], produto, unidades, tipo, FonteDeteccao.SENSOR_PESO,
        observacao=f"Prateleira '{prateleira.nome}'",
    )
    return evento, None
