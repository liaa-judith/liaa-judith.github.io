export type PapelUsuario = 'ADMIN' | 'PROPRIETARIO' | 'OPERADOR'

export interface Empresa {
  id: number
  nome: string
}

export interface Usuario {
  id: number
  nome: string
  email: string
  papel: PapelUsuario
  ativo: boolean
  empresa: Empresa
}

export interface Produto {
  id: number
  nome: string
  categoria: string | null
  preco: number
  quantidade_estoque: number
  estoque_minimo: number
  peso_unitario_g: number | null
  ativo: boolean
  tem_foto_referencia: boolean
  foto_referencia_b64: string | null
}

export interface ResultadoReconhecimento {
  produto_id: number
  nome: string
  similaridade: number
}

export interface Reconhecimento {
  melhores: ResultadoReconhecimento[]
}

export type StatusSessao = 'EM_ANDAMENTO' | 'PAGA' | 'CANCELADA'
export type TipoEventoDeteccao = 'RETIRADA' | 'DEVOLUCAO'
export type FonteDeteccao = 'SIMULADO' | 'SENSOR_PESO' | 'CAMERA_REAL'

export interface Prateleira {
  id: number
  nome: string
  produto_id: number
  peso_atual_g: number
  produto: Produto
}

export interface LeituraSensor {
  prateleira: Prateleira
  evento: EventoDeteccao | null
  aviso: string | null
}

export interface ItemCesta {
  produto_id: number
  quantidade_detectada: number
  quantidade_paga: number | null
  produto: Produto
}

export interface EventoDeteccao {
  id: number
  produto_id: number
  tipo: TipoEventoDeteccao
  quantidade: number
  fonte: FonteDeteccao
  observacao: string | null
  data_hora: string
}

export interface Sessao {
  id: number
  codigo: string
  status: StatusSessao
  valor_total: number | null
  created_at: string
  pago_em: string | null
  itens: ItemCesta[]
  eventos: EventoDeteccao[]
}

export interface Divergencia {
  produto_id: number
  produto_nome: string
  quantidade_detectada: number
  quantidade_paga: number
}

export interface ResultadoPagamento {
  sessao: Sessao
  divergencias: Divergencia[]
}

export interface ProdutoEmBaixa {
  produto_id: number
  nome: string
  quantidade_estoque: number
  estoque_minimo: number
}

export interface Dashboard {
  sessoes_em_andamento: number
  sessoes_pagas_hoje: number
  faturamento_hoje: number
  divergencias_hoje: number
  produtos_em_baixa: ProdutoEmBaixa[]
}
