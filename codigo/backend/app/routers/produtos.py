from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import exigir_papeis, obter_usuario_atual
from app.models.enums import PapelUsuario
from app.models.models import Produto, Usuario
from app.schemas.schemas import (
    FotoReferenciaPedido,
    ProdutoAtualizacaoPedido,
    ProdutoPedido,
    ProdutoResposta,
    ReconhecimentoPedido,
    ReconhecimentoResposta,
    ReconhecimentoResultado,
)
from app.services.reconhecimento_service import calcular_histograma, comparar_histogramas

router = APIRouter(prefix="/api/v1/products", tags=["produtos"])


def _buscar(db: Session, empresa_id: int, produto_id: int) -> Produto:
    produto = db.scalar(select(Produto).where(Produto.id == produto_id, Produto.empresa_id == empresa_id))
    if not produto:
        raise HTTPException(status_code=404, detail="Produto não encontrado.")
    return produto


@router.post("", response_model=ProdutoResposta, status_code=status.HTTP_201_CREATED)
def criar_produto(
    pedido: ProdutoPedido,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO)),
) -> Produto:
    produto = Produto(**pedido.model_dump(), empresa_id=usuario.empresa_id)
    db.add(produto)
    db.commit()
    db.refresh(produto)
    return produto


@router.get("", response_model=list[ProdutoResposta])
def listar_produtos(db: Session = Depends(get_db), usuario: Usuario = Depends(obter_usuario_atual)) -> list[Produto]:
    return list(db.scalars(select(Produto).where(Produto.empresa_id == usuario.empresa_id).order_by(Produto.nome)))


@router.patch("/{produto_id}", response_model=ProdutoResposta)
def atualizar_produto(
    produto_id: int,
    pedido: ProdutoAtualizacaoPedido,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO)),
) -> Produto:
    produto = _buscar(db, usuario.empresa_id, produto_id)
    for campo, valor in pedido.model_dump(exclude_unset=True).items():
        setattr(produto, campo, valor)
    db.commit()
    db.refresh(produto)
    return produto


@router.delete("/{produto_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def excluir_produto(
    produto_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO)),
) -> None:
    produto = _buscar(db, usuario.empresa_id, produto_id)
    db.delete(produto)
    db.commit()


@router.put("/{produto_id}/photo", response_model=ProdutoResposta)
def definir_foto_referencia(
    produto_id: int,
    pedido: FotoReferenciaPedido,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(exigir_papeis(PapelUsuario.PROPRIETARIO)),
) -> Produto:
    """Cadastra a foto de referencia de um produto (primeira etapa do
    reconhecimento por foto - ver reconhecimento_service.py)."""
    produto = _buscar(db, usuario.empresa_id, produto_id)
    try:
        histograma = calcular_histograma(pedido.imagem_base64)
    except Exception as erro:
        raise HTTPException(status_code=400, detail=f"Não foi possível processar a imagem: {erro}") from erro
    produto.foto_referencia_b64 = pedido.imagem_base64
    produto.histograma_cor = json.dumps(histograma)
    db.commit()
    db.refresh(produto)
    return produto


@router.post("/recognize", response_model=ReconhecimentoResposta)
def reconhecer_produto(
    pedido: ReconhecimentoPedido,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(obter_usuario_atual),
) -> ReconhecimentoResposta:
    """Compara uma foto nova com as fotos de referencia cadastradas dos
    produtos dessa empresa e devolve os mais parecidos, do mais pro menos
    provavel. Sem nenhuma referencia cadastrada, a lista vem vazia."""
    try:
        histograma_novo = calcular_histograma(pedido.imagem_base64)
    except Exception as erro:
        raise HTTPException(status_code=400, detail=f"Não foi possível processar a imagem: {erro}") from erro

    produtos_com_referencia = list(
        db.scalars(
            select(Produto).where(
                Produto.empresa_id == usuario.empresa_id,
                Produto.histograma_cor.is_not(None),
                Produto.ativo.is_(True),
            )
        )
    )

    resultados = [
        ReconhecimentoResultado(
            produto_id=p.id, nome=p.nome, similaridade=comparar_histogramas(histograma_novo, json.loads(p.histograma_cor))
        )
        for p in produtos_com_referencia
    ]
    resultados.sort(key=lambda r: r.similaridade, reverse=True)
    return ReconhecimentoResposta(melhores=resultados[:3])
