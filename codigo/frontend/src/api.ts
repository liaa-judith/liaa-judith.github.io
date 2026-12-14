import type { Dashboard, LeituraSensor, Prateleira, Produto, Reconhecimento, ResultadoPagamento, Sessao, Usuario } from './types'

const API_URL = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000'
const CHAVE_TOKEN = 'ssv_token'

export class ApiError extends Error {}

export function obterToken(): string | null {
  return localStorage.getItem(CHAVE_TOKEN)
}

export function limparSessao(): void {
  localStorage.removeItem(CHAVE_TOKEN)
}

export async function login(email: string, senha: string): Promise<void> {
  const resposta = await fetch(`${API_URL}/api/v1/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, senha }),
  })
  if (!resposta.ok) {
    throw new ApiError('E-mail ou senha inválidos.')
  }
  const dados = await resposta.json()
  localStorage.setItem(CHAVE_TOKEN, dados.access_token)
}

export async function registrarEmpresa(nomeEmpresa: string, nomeUsuario: string, email: string, senha: string): Promise<void> {
  const resposta = await fetch(`${API_URL}/api/v1/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ nome_empresa: nomeEmpresa, nome_usuario: nomeUsuario, email, senha }),
  })
  if (!resposta.ok) {
    const corpo = await resposta.json().catch(() => null)
    throw new ApiError(
      resposta.status === 409 ? 'Já existe uma conta com esse e-mail.' : (corpo?.detail ?? 'Não foi possível criar a conta agora.')
    )
  }
  const dados = await resposta.json()
  localStorage.setItem(CHAVE_TOKEN, dados.access_token)
}

function formatarDetalheErro(detail: unknown): string | null {
  if (!detail) return null
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (item && typeof item === 'object' && 'msg' in item) {
          const campo = Array.isArray((item as { loc?: unknown[] }).loc) ? (item as { loc: unknown[] }).loc.at(-1) : undefined
          return campo ? `${campo}: ${(item as { msg: string }).msg}` : String((item as { msg: string }).msg)
        }
        return String(item)
      })
      .join(' · ')
  }
  return null
}

async function chamada<T>(caminho: string, opcoes: RequestInit = {}): Promise<T> {
  const token = obterToken()
  const resposta = await fetch(`${API_URL}${caminho}`, {
    ...opcoes,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...opcoes.headers,
    },
  })
  if (resposta.status === 401) {
    limparSessao()
    throw new ApiError('Sessão expirada — entre novamente.')
  }
  if (!resposta.ok) {
    const corpo = await resposta.json().catch(() => null)
    throw new ApiError(formatarDetalheErro(corpo?.detail) ?? `Erro ao chamar a API (${resposta.status}).`)
  }
  if (resposta.status === 204) return undefined as T
  return resposta.json()
}

export const eu = () => chamada<Usuario>('/api/v1/auth/me')

export const listarProdutos = () => chamada<Produto[]>('/api/v1/products')
export const criarProduto = (dados: unknown) => chamada<Produto>('/api/v1/products', { method: 'POST', body: JSON.stringify(dados) })
export const atualizarProduto = (id: number, dados: unknown) =>
  chamada<Produto>(`/api/v1/products/${id}`, { method: 'PATCH', body: JSON.stringify(dados) })
export const excluirProduto = (id: number) => chamada<void>(`/api/v1/products/${id}`, { method: 'DELETE' })
export const definirFotoReferencia = (id: number, imagemBase64: string) =>
  chamada<Produto>(`/api/v1/products/${id}/photo`, { method: 'PUT', body: JSON.stringify({ imagem_base64: imagemBase64 }) })
export const reconhecerProduto = (imagemBase64: string) =>
  chamada<Reconhecimento>('/api/v1/products/recognize', { method: 'POST', body: JSON.stringify({ imagem_base64: imagemBase64 }) })

export const listarSessoes = (apenasEmAndamento = false) =>
  chamada<Sessao[]>(`/api/v1/sessions${apenasEmAndamento ? '?apenas_em_andamento=true' : ''}`)
export const iniciarSessao = () => chamada<Sessao>('/api/v1/sessions', { method: 'POST' })
export const obterSessao = (id: number) => chamada<Sessao>(`/api/v1/sessions/${id}`)
export const simularDeteccao = (sessaoId: number, produtoId: number, quantidade: number, tipo: 'RETIRADA' | 'DEVOLUCAO') =>
  chamada<Sessao>(`/api/v1/sessions/${sessaoId}/detect`, {
    method: 'POST',
    // chave unica por clique - se o clique for enviado duas vezes (duplo clique, retry de rede),
    // o backend ignora a segunda e nao desconta o estoque de novo.
    body: JSON.stringify({ produto_id: produtoId, quantidade, tipo, fonte: 'SIMULADO', chave_idempotencia: crypto.randomUUID() }),
  })
export const pagarSessao = (sessaoId: number, itens: { produto_id: number; quantidade_paga: number }[]) =>
  chamada<ResultadoPagamento>(`/api/v1/sessions/${sessaoId}/pay`, { method: 'POST', body: JSON.stringify({ itens }) })
export const cancelarSessao = (sessaoId: number) => chamada<Sessao>(`/api/v1/sessions/${sessaoId}/cancel`, { method: 'POST' })

export const obterDashboard = () => chamada<Dashboard>('/api/v1/dashboard')

export const listarPrateleiras = () => chamada<Prateleira[]>('/api/v1/shelves')
export const criarPrateleira = (nome: string, produtoId: number, pesoAtualG: number) =>
  chamada<Prateleira>('/api/v1/shelves', {
    method: 'POST',
    body: JSON.stringify({ nome, produto_id: produtoId, peso_atual_g: pesoAtualG }),
  })
export const excluirPrateleira = (id: number) => chamada<void>(`/api/v1/shelves/${id}`, { method: 'DELETE' })
export const simularLeituraSensor = (prateleiraId: number, pesoAtualG: number) =>
  chamada<LeituraSensor>(`/api/v1/shelves/${prateleiraId}/reading`, {
    method: 'POST',
    body: JSON.stringify({ peso_atual_g: pesoAtualG, chave_idempotencia: crypto.randomUUID() }),
  })

// ---------- Tela do cliente (sem login: quem identifica a sessao e o codigo SS-XXXXXX) ----------
export interface ItemCestaCliente { produto_id: number; nome: string; preco: number; quantidade: number; subtotal: number }
export interface EventoCliente { tipo: 'RETIRADA' | 'DEVOLUCAO'; produto_nome: string; quantidade: number; data_hora: string }
export interface CestaCliente {
  codigo: string
  status: 'EM_ANDAMENTO' | 'PAGA' | 'CANCELADA'
  loja: string
  itens: ItemCestaCliente[]
  total: number
  total_unidades: number
  eventos_recentes: EventoCliente[]
  pago_em: string | null
}

async function chamadaPublica<T>(caminho: string, opcoes: RequestInit = {}): Promise<T> {
  const resposta = await fetch(`${API_URL}${caminho}`, { ...opcoes, headers: { 'Content-Type': 'application/json' } })
  if (!resposta.ok) {
    const corpo = await resposta.json().catch(() => null)
    throw new ApiError(formatarDetalheErro(corpo?.detail) ?? `Erro ao chamar a API (${resposta.status}).`)
  }
  return resposta.json()
}

export const entrarNaLoja = (empresaId: number) =>
  chamadaPublica<CestaCliente>('/api/v1/loja/entrar', { method: 'POST', body: JSON.stringify({ empresa_id: empresaId }) })
export const verCesta = (codigo: string) => chamadaPublica<CestaCliente>(`/api/v1/loja/sessao/${encodeURIComponent(codigo)}`)
export const pagarCesta = (codigo: string) =>
  chamadaPublica<CestaCliente>(`/api/v1/loja/sessao/${encodeURIComponent(codigo)}/pagar`, { method: 'POST' })
export const sairSemComprar = (codigo: string) =>
  chamadaPublica<CestaCliente>(`/api/v1/loja/sessao/${encodeURIComponent(codigo)}/sair`, { method: 'POST' })

// Somente na demonstracao (VITE_DEMO): prateleira para o visitante "pegar" produtos, no lugar da camera.
export const produtosDaLoja = () => chamadaPublica<Produto[]>('/api/v1/loja/produtos')
export const pegarOuDevolver = (codigo: string, produtoId: number, tipo: 'RETIRADA' | 'DEVOLUCAO') =>
  chamadaPublica<CestaCliente>(`/api/v1/loja/sessao/${encodeURIComponent(codigo)}/detectar`, { method: 'POST', body: JSON.stringify({ produto_id: produtoId, tipo }) })
