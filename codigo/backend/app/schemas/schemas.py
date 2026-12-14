"""Schemas Pydantic — formato de entrada e saída da API."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import FonteDeteccao, PapelUsuario, StatusRevisao, StatusSessao, TipoEventoDeteccao

# ---------- Auth ----------


class LoginPedido(BaseModel):
    email: str
    senha: str


class CadastroEmpresaPedido(BaseModel):
    nome_empresa: str
    nome_usuario: str
    email: str
    senha: str


class TokenResposta(BaseModel):
    access_token: str
    token_type: str = "bearer"


class EmpresaResposta(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nome: str


class UsuarioResposta(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nome: str
    email: str
    papel: PapelUsuario
    ativo: bool
    empresa: EmpresaResposta


# ---------- Produto ----------


class ProdutoPedido(BaseModel):
    nome: str
    categoria: str | None = None
    preco: float
    quantidade_estoque: int = 0
    estoque_minimo: int = 5
    peso_unitario_g: float | None = None


class ProdutoAtualizacaoPedido(BaseModel):
    nome: str | None = None
    categoria: str | None = None
    preco: float | None = None
    quantidade_estoque: int | None = None
    estoque_minimo: int | None = None
    peso_unitario_g: float | None = None
    ativo: bool | None = None


class ProdutoResposta(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nome: str
    categoria: str | None
    preco: float
    quantidade_estoque: int
    estoque_minimo: int
    peso_unitario_g: float | None
    ativo: bool
    tem_foto_referencia: bool
    foto_referencia_b64: str | None


class FotoReferenciaPedido(BaseModel):
    imagem_base64: str


class ReconhecimentoPedido(BaseModel):
    imagem_base64: str


class ReconhecimentoResultado(BaseModel):
    produto_id: int
    nome: str
    similaridade: float


class ReconhecimentoResposta(BaseModel):
    melhores: list[ReconhecimentoResultado]


# ---------- Sessão / cesta ----------


class DetectarPedido(BaseModel):
    produto_id: int
    quantidade: int = 1
    tipo: TipoEventoDeteccao = TipoEventoDeteccao.RETIRADA
    fonte: FonteDeteccao = FonteDeteccao.SIMULADO
    chave_idempotencia: str | None = None


class ItemPagamento(BaseModel):
    produto_id: int
    quantidade_paga: int


class PagarPedido(BaseModel):
    itens: list[ItemPagamento]


class ItemCestaResposta(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    produto_id: int
    quantidade_detectada: int
    quantidade_paga: int | None
    produto: ProdutoResposta


class EventoDeteccaoResposta(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    produto_id: int
    tipo: TipoEventoDeteccao
    quantidade: int
    fonte: FonteDeteccao
    observacao: str | None
    data_hora: datetime


class SessaoResposta(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    codigo: str
    status: StatusSessao
    valor_total: float | None
    created_at: datetime
    pago_em: datetime | None
    itens: list[ItemCestaResposta]
    eventos: list[EventoDeteccaoResposta]


class DivergenciaResposta(BaseModel):
    produto_id: int
    produto_nome: str
    quantidade_detectada: int
    quantidade_paga: int


class ResultadoPagamento(BaseModel):
    sessao: SessaoResposta
    divergencias: list[DivergenciaResposta]


# ---------- Prateleira (sensor de peso) ----------


class PrateleiraPedido(BaseModel):
    nome: str
    produto_id: int
    peso_atual_g: float = 0.0


class PrateleiraAtualizacaoPedido(BaseModel):
    nome: str | None = None
    peso_atual_g: float | None = None


class PrateleiraResposta(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nome: str
    produto_id: int
    peso_atual_g: float
    produto: ProdutoResposta


class LeituraSensorPedido(BaseModel):
    peso_atual_g: float
    chave_idempotencia: str | None = None


class LeituraSensorResposta(BaseModel):
    prateleira: PrateleiraResposta
    evento: EventoDeteccaoResposta | None
    aviso: str | None


# ---------- Deteccao por camera (CAMERA_REAL) ----------


class DeteccaoCameraPedido(BaseModel):
    imagem_base64: str
    sessao_id: int
    tipo: TipoEventoDeteccao = TipoEventoDeteccao.RETIRADA
    quantidade: int = 1
    chave_idempotencia: str | None = None


class DeteccaoCameraResposta(BaseModel):
    produto_id: int
    nome: str
    confianca: float
    fonte: FonteDeteccao = FonteDeteccao.CAMERA_REAL
    status: str  # "CONFIRMADO" ou "REVISAO_PENDENTE"
    revisao_id: int | None = None


class RevisaoDeteccaoResposta(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sessao_id: int
    prateleira_id: int
    produto_id: int
    tipo: TipoEventoDeteccao
    quantidade: int
    confianca: float
    status: StatusRevisao
    criado_em: datetime
    produto: ProdutoResposta


# ---------- Dashboard ----------


class ProdutoEmBaixaResposta(BaseModel):
    produto_id: int
    nome: str
    quantidade_estoque: int
    estoque_minimo: int


class DashboardResposta(BaseModel):
    sessoes_em_andamento: int
    sessoes_pagas_hoje: int
    faturamento_hoje: float
    divergencias_hoje: int
    produtos_em_baixa: list[ProdutoEmBaixaResposta]
