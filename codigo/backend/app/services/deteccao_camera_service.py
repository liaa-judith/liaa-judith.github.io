"""Deteccao por camera (FonteDeteccao.CAMERA_REAL) - primeira integracao real
do fluxo descrito na arquitetura do projeto. Reaproveita o mesmo pipeline de
eventos que a deteccao simulada e o sensor de peso ja usam
(sessao_service.registrar_deteccao), so muda a origem da confianca.

O calculo de confianca hoje ainda usa a comparacao de cor
(reconhecimento_service) como modelo provisorio - trocar isso pelo modelo
YOLOv8 treinado (ver ml/treinar_modelo.ipynb) nao deve exigir mudar nada
daqui pra baixo, so a funcao que calcula `confianca`."""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.enums import FonteDeteccao, TipoEventoDeteccao
from app.models.models import Prateleira, Produto, RevisaoDeteccao, SessaoCompra
from app.services.reconhecimento_service import calcular_histograma, comparar_histogramas
from app.services.sessao_service import registrar_deteccao


class ProdutoSemReferenciaError(Exception):
    """A prateleira aponta pra um produto sem foto de referencia cadastrada -
    nao ha com o que comparar a foto nova, entao nao da pra calcular confianca
    nenhuma ainda."""


def processar_deteccao_camera(
    db: Session,
    empresa_id: int,
    sessao: SessaoCompra,
    prateleira: Prateleira,
    produto: Produto,
    tipo: TipoEventoDeteccao,
    quantidade: int,
    imagem_base64: str,
) -> tuple[float, str, RevisaoDeteccao | None]:
    if not produto.histograma_cor:
        raise ProdutoSemReferenciaError(
            f'Produto "{produto.nome}" ainda nao tem foto de referencia cadastrada.'
        )

    histograma_novo = calcular_histograma(imagem_base64)
    confianca = comparar_histogramas(histograma_novo, json.loads(produto.histograma_cor))

    if confianca >= settings.camera_confidence_threshold:
        registrar_deteccao(db, sessao, produto, quantidade, tipo, FonteDeteccao.CAMERA_REAL)
        return confianca, "CONFIRMADO", None

    revisao = RevisaoDeteccao(
        empresa_id=empresa_id,
        sessao_id=sessao.id,
        prateleira_id=prateleira.id,
        produto_id=produto.id,
        tipo=tipo,
        quantidade=quantidade,
        confianca=confianca,
    )
    db.add(revisao)
    db.flush()
    return confianca, "REVISAO_PENDENTE", revisao
