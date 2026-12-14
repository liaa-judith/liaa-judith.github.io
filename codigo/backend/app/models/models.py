"""Modelos ORM (SQLAlchemy) — uma classe por tabela."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import FonteDeteccao, PapelUsuario, StatusRevisao, StatusSessao, TipoEventoDeteccao


def agora() -> datetime:
    return datetime.now(timezone.utc)


class Empresa(Base):
    """Um cliente do SmartStock Vision — cada empresa enxerga só os proprios
    usuarios, produtos, prateleiras e sessoes (isolamento multi-empresa)."""

    __tablename__ = "empresas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(160))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"))
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    senha_hash: Mapped[str] = mapped_column(String(255))
    papel: Mapped[PapelUsuario] = mapped_column(Enum(PapelUsuario))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)

    empresa: Mapped["Empresa"] = relationship()


class Produto(Base):
    __tablename__ = "produtos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"))
    nome: Mapped[str] = mapped_column(String(160))
    categoria: Mapped[str | None] = mapped_column(String(80), nullable=True)
    preco: Mapped[float] = mapped_column(Float)
    quantidade_estoque: Mapped[int] = mapped_column(Integer, default=0)
    estoque_minimo: Mapped[int] = mapped_column(Integer, default=5)
    peso_unitario_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Reconhecimento por foto (Marco 3, primeira etapa - ver services/reconhecimento_service.py):
    # guarda a foto de referencia (base64) e o histograma de cor ja calculado dela, pra comparar
    # rapido com uma foto nova sem precisar reprocessar a referencia toda vez.
    foto_referencia_b64: Mapped[str | None] = mapped_column(Text, nullable=True)
    histograma_cor: Mapped[str | None] = mapped_column(Text, nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)

    @property
    def tem_foto_referencia(self) -> bool:
        return self.histograma_cor is not None


class SessaoCompra(Base):
    """Um cliente na loja — identificado por um código temporário, nunca por
    reconhecimento facial (decisão registrada na Seção 16 do Marco 1)."""

    __tablename__ = "sessoes_compra"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"))
    codigo: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    status: Mapped[StatusSessao] = mapped_column(Enum(StatusSessao), default=StatusSessao.EM_ANDAMENTO)
    valor_total: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    pago_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    itens: Mapped[list["ItemCesta"]] = relationship(back_populates="sessao", order_by="ItemCesta.id")
    eventos: Mapped[list["EventoDeteccao"]] = relationship(back_populates="sessao", order_by="EventoDeteccao.data_hora")


class ItemCesta(Base):
    """Um produto dentro da cesta virtual de uma sessão — a quantidade
    detectada é a soma dos eventos de retirada/devolução até agora."""

    __tablename__ = "itens_cesta"
    __table_args__ = (UniqueConstraint("sessao_id", "produto_id", name="uq_item_cesta_sessao_produto"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sessao_id: Mapped[int] = mapped_column(ForeignKey("sessoes_compra.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade_detectada: Mapped[int] = mapped_column(Integer, default=0)
    quantidade_paga: Mapped[int | None] = mapped_column(Integer, nullable=True)

    sessao: Mapped["SessaoCompra"] = relationship(back_populates="itens")
    produto: Mapped["Produto"] = relationship()


class Prateleira(Base):
    """Um slot físico de prateleira com sensor de peso, associado a um único
    produto — a variação de peso lida vira unidades retiradas/devolvidas
    (ver services/prateleira_service.py)."""

    __tablename__ = "prateleiras"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"))
    nome: Mapped[str] = mapped_column(String(120))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    peso_atual_g: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)

    produto: Mapped["Produto"] = relationship()


class EventoDeteccao(Base):
    """Histórico imutável de cada evento de retirada/devolução — nunca apagado,
    igual ao princípio de rastreamento já usado no FLUVIAL TRACK."""

    __tablename__ = "eventos_deteccao"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sessao_id: Mapped[int] = mapped_column(ForeignKey("sessoes_compra.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    tipo: Mapped[TipoEventoDeteccao] = mapped_column(Enum(TipoEventoDeteccao))
    quantidade: Mapped[int] = mapped_column(Integer)
    fonte: Mapped[FonteDeteccao] = mapped_column(Enum(FonteDeteccao), default=FonteDeteccao.SIMULADO)
    observacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    data_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)

    sessao: Mapped["SessaoCompra"] = relationship(back_populates="eventos")
    produto: Mapped["Produto"] = relationship()


class ChaveIdempotencia(Base):
    """Marca uma acao (detectar retirada/devolucao, ler sensor de peso) como ja
    processada - se o mesmo clique/requisicao chegar de novo (duplo clique, retry
    de rede), a chave repetida e barrada aqui antes de descontar o estoque duas
    vezes. Escopada por empresa: a mesma chave pode, em teoria, existir em
    empresas diferentes sem conflito."""

    __tablename__ = "chaves_idempotencia"
    __table_args__ = (UniqueConstraint("empresa_id", "chave", name="uq_idempotencia_empresa_chave"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"))
    chave: Mapped[str] = mapped_column(String(100))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class RevisaoDeteccao(Base):
    """Deteccao por camera com confianca abaixo do limite - fica pendente de
    confirmacao humana em vez de descontar o estoque direto (evita registrar
    automaticamente algo que o modelo nao teve certeza suficiente)."""

    __tablename__ = "revisoes_deteccao"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"))
    sessao_id: Mapped[int] = mapped_column(ForeignKey("sessoes_compra.id"))
    prateleira_id: Mapped[int] = mapped_column(ForeignKey("prateleiras.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    tipo: Mapped[TipoEventoDeteccao] = mapped_column(Enum(TipoEventoDeteccao))
    quantidade: Mapped[int] = mapped_column(Integer)
    confianca: Mapped[float] = mapped_column(Float)
    status: Mapped[StatusRevisao] = mapped_column(Enum(StatusRevisao), default=StatusRevisao.PENDENTE)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    resolvido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    sessao: Mapped["SessaoCompra"] = relationship()
    prateleira: Mapped["Prateleira"] = relationship()
    produto: Mapped["Produto"] = relationship()
