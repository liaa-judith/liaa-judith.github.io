import { type FormEvent, useEffect, useRef, useState } from 'react'
import {
  ApiError,
  atualizarProduto,
  cancelarSessao,
  criarPrateleira,
  criarProduto,
  definirFotoReferencia,
  excluirPrateleira,
  excluirProduto,
  iniciarSessao,
  listarPrateleiras,
  listarProdutos,
  listarSessoes,
  obterDashboard,
  obterSessao,
  pagarSessao,
  reconhecerProduto,
  simularDeteccao,
  simularLeituraSensor,
} from '../api'
import type { Dashboard, Divergencia, Prateleira, Produto, ResultadoReconhecimento, Sessao, StatusSessao, Usuario } from '../types'

// Devolve a data URL completa (com o "data:image/...;base64," na frente) - assim da pra usar
// direto num <img src> sem precisar adivinhar o formato do arquivo escolhido, e o backend ja
// sabe extrair só a parte em base64 antes de processar a imagem.
function arquivoParaBase64(arquivo: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const leitor = new FileReader()
    leitor.onerror = () => reject(new Error('Não foi possível ler o arquivo.'))
    leitor.onload = () => resolve(String(leitor.result))
    leitor.readAsDataURL(arquivo)
  })
}

const cartao = 'rounded-2xl border border-visao-100 bg-white p-5 shadow-sm shadow-visao-950/5'
const campo = 'rounded-lg border border-visao-100 bg-white px-3 py-2 text-sm text-visao-950 focus:border-scan-500 focus:outline-none focus:ring-2 focus:ring-scan-500/25'
const rotulo = 'text-[11px] font-medium uppercase tracking-wide text-visao-500'
const botao = 'rounded-lg bg-visao-900 px-4 py-2 text-sm font-semibold text-white transition hover:bg-visao-800 disabled:cursor-not-allowed disabled:opacity-50'
const botaoAccent = 'rounded-lg bg-scan-500 px-4 py-2 text-sm font-semibold text-visao-950 transition hover:bg-scan-400 disabled:cursor-not-allowed disabled:opacity-50'
const botaoSecundario = 'rounded-lg border border-visao-200 px-3 py-1.5 text-xs font-medium text-visao-700 transition hover:bg-visao-50'
const botaoPerigo = 'rounded-lg border border-red-200 px-3 py-1.5 text-xs font-medium text-red-600 transition hover:bg-red-50'

function mensagemErro(erro: unknown): string {
  return erro instanceof ApiError ? erro.message : 'Não foi possível completar a ação agora.'
}

const ABAS = ['dashboard', 'produtos', 'prateleiras', 'loja', 'sessoes', 'reconhecimento'] as const
type Aba = (typeof ABAS)[number]
const ABA_LABEL: Record<Aba, string> = {
  dashboard: 'Dashboard',
  produtos: 'Produtos',
  prateleiras: '⚖️ Sensores de prateleira',
  loja: '🛒 Simular loja',
  sessoes: 'Sessões',
  reconhecimento: '📷 Reconhecimento',
}

export function Painel({ usuario, onSair }: { usuario: Usuario; onSair: () => void }) {
  const [aba, setAba] = useState<Aba>('loja')

  return (
    <div className="min-h-screen bg-papel">
      <header className="border-b border-visao-800 bg-visao-950">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-scan-500/15 text-base">🛒</span>
            <div>
              <p className="font-display text-base font-semibold text-white">SmartStock Vision</p>
              <p className="text-[11px] text-visao-100/50">{usuario.empresa.nome}</p>
            </div>
          </div>
          <nav className="flex flex-wrap gap-1 rounded-full bg-white/10 p-1 text-xs">
            {ABAS.map((a) => (
              <button
                key={a}
                onClick={() => setAba(a)}
                className={`rounded-full px-3.5 py-1.5 font-medium transition ${aba === a ? 'bg-scan-500 text-visao-950' : 'text-white/75 hover:text-white'}`}
              >
                {ABA_LABEL[a]}
              </button>
            ))}
          </nav>
          <div className="flex items-center gap-3 text-xs text-visao-100/70">
            <span>{usuario.nome} · {usuario.papel}</span>
            <button onClick={onSair} className="rounded-full border border-white/20 px-3 py-1.5 text-white/80 hover:bg-white/10">Sair</button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-5 py-8">
        {aba === 'dashboard' && <SecaoDashboard />}
        {aba === 'produtos' && <SecaoProdutos />}
        {aba === 'prateleiras' && <SecaoPrateleiras />}
        {aba === 'loja' && <SecaoSimularLoja />}
        {aba === 'sessoes' && <SecaoSessoes />}
        {aba === 'reconhecimento' && <SecaoReconhecimento />}
      </main>
    </div>
  )
}

function Mensagem({ texto, tipo }: { texto: string; tipo: 'ok' | 'erro' }) {
  return (
    <p className={`text-xs ${tipo === 'ok' ? 'text-emerald-600' : 'text-red-600'}`}>{texto}</p>
  )
}

// ---------- Dashboard ----------

function SecaoDashboard() {
  const [dados, setDados] = useState<Dashboard | null>(null)
  const [erro, setErro] = useState('')

  function carregar() {
    obterDashboard().then(setDados).catch((e) => setErro(mensagemErro(e)))
  }
  useEffect(() => { carregar(); const t = setInterval(carregar, 8000); return () => clearInterval(t) }, [])

  if (erro) return <p className="text-sm text-red-600">{erro}</p>
  if (!dados) return <p className="text-sm text-visao-400">Carregando…</p>

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Estatistica rotulo="Sessões em andamento" valor={String(dados.sessoes_em_andamento)} />
        <Estatistica rotulo="Vendas hoje" valor={String(dados.sessoes_pagas_hoje)} />
        <Estatistica rotulo="Faturamento hoje" valor={`R$ ${dados.faturamento_hoje.toFixed(2)}`} />
        <Estatistica rotulo="Divergências hoje" valor={String(dados.divergencias_hoje)} destaque={dados.divergencias_hoje > 0} />
      </div>

      <div className={cartao}>
        <h2 className="font-display text-base font-semibold text-visao-950">Produtos em baixa</h2>
        {dados.produtos_em_baixa.length === 0 && <p className="mt-2 text-sm text-visao-400">Nenhum produto abaixo do estoque mínimo.</p>}
        <ul className="mt-3 space-y-2">
          {dados.produtos_em_baixa.map((p) => (
            <li key={p.produto_id} className="flex items-center justify-between rounded-lg border border-alerta-100 bg-alerta-100/40 px-3 py-2 text-sm">
              <span>{p.nome}</span>
              <span className="font-mono text-xs text-alerta-600">{p.quantidade_estoque} / mín. {p.estoque_minimo}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}

function Estatistica({ rotulo: label, valor, destaque }: { rotulo: string; valor: string; destaque?: boolean }) {
  return (
    <div className={cartao}>
      <p className="text-[11px] font-medium uppercase tracking-wide text-visao-400">{label}</p>
      <p className={`mt-1 font-display text-2xl font-semibold ${destaque ? 'text-alerta-600' : 'text-visao-950'}`}>{valor}</p>
    </div>
  )
}

// ---------- Produtos ----------

function SecaoProdutos() {
  const [lista, setLista] = useState<Produto[]>([])
  const [msg, setMsg] = useState<{ texto: string; tipo: 'ok' | 'erro' } | null>(null)
  const [enviando, setEnviando] = useState(false)

  function carregar() {
    listarProdutos().then(setLista).catch((e) => setMsg({ texto: mensagemErro(e), tipo: 'erro' }))
  }
  useEffect(carregar, [])

  async function criar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (enviando) return
    setEnviando(true)
    const formEl = e.currentTarget
    const form = new FormData(formEl)
    try {
      await criarProduto({
        nome: String(form.get('nome')),
        categoria: String(form.get('categoria') || '') || null,
        preco: Number(form.get('preco')),
        quantidade_estoque: Number(form.get('quantidade_estoque') || 0),
        estoque_minimo: Number(form.get('estoque_minimo') || 5),
        peso_unitario_g: form.get('peso_unitario_g') ? Number(form.get('peso_unitario_g')) : null,
      })
      setMsg({ texto: 'Produto cadastrado!', tipo: 'ok' })
      formEl.reset()
      carregar()
    } catch (err) {
      setMsg({ texto: mensagemErro(err), tipo: 'erro' })
    } finally {
      setEnviando(false)
    }
  }

  async function ajustarEstoque(produto: Produto, delta: number) {
    try {
      await atualizarProduto(produto.id, { quantidade_estoque: Math.max(0, produto.quantidade_estoque + delta) })
      carregar()
    } catch (err) {
      setMsg({ texto: mensagemErro(err), tipo: 'erro' })
    }
  }

  async function excluir(produto: Produto) {
    if (!confirm(`Excluir "${produto.nome}"?`)) return
    try {
      await excluirProduto(produto.id)
      carregar()
    } catch (err) {
      setMsg({ texto: mensagemErro(err), tipo: 'erro' })
    }
  }

  async function enviarFotoReferencia(produto: Produto, arquivo: File) {
    try {
      const base64 = await arquivoParaBase64(arquivo)
      await definirFotoReferencia(produto.id, base64)
      setMsg({ texto: `Foto de referência de "${produto.nome}" salva!`, tipo: 'ok' })
      carregar()
    } catch (err) {
      setMsg({ texto: mensagemErro(err), tipo: 'erro' })
    }
  }

  return (
    <div className="grid gap-5 md:grid-cols-2">
      <form onSubmit={criar} className={`${cartao} flex flex-col gap-3`}>
        <p className="font-display text-base font-semibold text-visao-950">Novo produto</p>
        <label className={rotulo}>Nome</label>
        <input name="nome" required className={campo} placeholder="Ex: Batata frita 100g" />
        <label className={rotulo}>Categoria (opcional)</label>
        <input name="categoria" className={campo} placeholder="Ex: Snacks" />
        <div className="grid grid-cols-3 gap-2">
          <div>
            <label className={rotulo}>Preço (R$)</label>
            <input name="preco" type="number" step="0.01" required className={campo} />
          </div>
          <div>
            <label className={rotulo}>Estoque</label>
            <input name="quantidade_estoque" type="number" defaultValue={0} className={campo} />
          </div>
          <div>
            <label className={rotulo}>Mínimo</label>
            <input name="estoque_minimo" type="number" defaultValue={5} className={campo} />
          </div>
        </div>
        <div>
          <label className={rotulo}>Peso da unidade em gramas (opcional)</label>
          <input name="peso_unitario_g" type="number" step="0.1" className={campo} placeholder="Ex: 100 — só necessário pra usar sensor de peso na prateleira" />
        </div>
        <button type="submit" disabled={enviando} className={botao}>{enviando ? 'Cadastrando…' : 'Cadastrar produto'}</button>
        {msg && <Mensagem {...msg} />}
      </form>

      <div className={`${cartao} max-h-[32rem] overflow-y-auto`}>
        <p className="font-display text-base font-semibold text-visao-950">Produtos cadastrados</p>
        <ul className="mt-3 space-y-2 text-sm">
          {lista.map((p) => (
            <li key={p.id} className="rounded-lg border border-visao-100 px-3 py-2">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <p className="font-medium text-visao-950">{p.nome}</p>
                  <p className="text-xs text-visao-400">{p.categoria ?? 'sem categoria'} · R$ {p.preco.toFixed(2)}</p>
                </div>
                <button type="button" className={botaoPerigo} onClick={() => excluir(p)}>Excluir</button>
              </div>
              <div className="mt-2 flex items-center gap-2">
                <button type="button" className={botaoSecundario} onClick={() => ajustarEstoque(p, -1)}>−</button>
                <span className={`font-mono text-sm ${p.quantidade_estoque <= p.estoque_minimo ? 'text-alerta-600' : 'text-visao-700'}`}>
                  {p.quantidade_estoque} em estoque
                </span>
                <button type="button" className={botaoSecundario} onClick={() => ajustarEstoque(p, 1)}>+</button>
              </div>
              <div className="mt-2 flex items-center gap-2 text-xs">
                <label htmlFor={`foto-${p.id}`} className={`${botaoSecundario} cursor-pointer`}>
                  {p.tem_foto_referencia ? '📷 Trocar foto' : '📷 Adicionar foto de referência'}
                </label>
                <input
                  id={`foto-${p.id}`}
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={(e) => {
                    const arquivo = e.target.files?.[0]
                    if (arquivo) enviarFotoReferencia(p, arquivo)
                    e.target.value = ''
                  }}
                />
                {p.tem_foto_referencia && <span className="text-visao-400">referência cadastrada</span>}
              </div>
            </li>
          ))}
          {!lista.length && <p className="text-xs text-visao-400">Nenhum produto ainda.</p>}
        </ul>
      </div>
    </div>
  )
}

// ---------- Prateleiras (sensor de peso) ----------

function SecaoPrateleiras() {
  const [produtos, setProdutos] = useState<Produto[]>([])
  const [lista, setLista] = useState<Prateleira[]>([])
  const [novasLeituras, setNovasLeituras] = useState<Record<number, string>>({})
  const [avisos, setAvisos] = useState<Record<number, string>>({})
  const [msg, setMsg] = useState<{ texto: string; tipo: 'ok' | 'erro' } | null>(null)
  const [enviando, setEnviando] = useState(false)

  function carregar() {
    listarPrateleiras().then(setLista).catch((e) => setMsg({ texto: mensagemErro(e), tipo: 'erro' }))
    listarProdutos().then(setProdutos).catch(() => {})
  }
  useEffect(carregar, [])

  async function criar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (enviando) return
    setEnviando(true)
    const formEl = e.currentTarget
    const form = new FormData(formEl)
    const produtoId = Number(form.get('produto_id'))
    const produto = produtos.find((p) => p.id === produtoId)
    try {
      if (!produto?.peso_unitario_g) {
        throw new ApiError('Esse produto ainda não tem peso unitário cadastrado — defina em "Produtos" antes de criar a prateleira.')
      }
      const unidades = Number(form.get('unidades_iniciais') || 0)
      await criarPrateleira(String(form.get('nome')), produtoId, unidades * produto.peso_unitario_g)
      setMsg({ texto: 'Prateleira cadastrada!', tipo: 'ok' })
      formEl.reset()
      carregar()
    } catch (err) {
      setMsg({ texto: mensagemErro(err), tipo: 'erro' })
    } finally {
      setEnviando(false)
    }
  }

  async function excluir(prateleira: Prateleira) {
    if (!confirm(`Excluir "${prateleira.nome}"?`)) return
    try {
      await excluirPrateleira(prateleira.id)
      carregar()
    } catch (err) {
      setMsg({ texto: mensagemErro(err), tipo: 'erro' })
    }
  }

  async function enviarLeitura(prateleira: Prateleira) {
    const valor = novasLeituras[prateleira.id]
    if (valor === undefined || valor === '') return
    try {
      const resultado = await simularLeituraSensor(prateleira.id, Number(valor))
      setAvisos((a) => ({ ...a, [prateleira.id]: resultado.aviso ?? (resultado.evento ? `✅ ${resultado.evento.tipo === 'RETIRADA' ? 'Retirada' : 'Devolução'} de ${resultado.evento.quantidade} unidade(s) registrada.` : 'Sem mudança de unidades.') }))
      carregar()
    } catch (err) {
      setMsg({ texto: mensagemErro(err), tipo: 'erro' })
    }
  }

  return (
    <div className="grid gap-5 md:grid-cols-2">
      <form onSubmit={criar} className={`${cartao} flex flex-col gap-3`}>
        <p className="font-display text-base font-semibold text-visao-950">Nova prateleira (sensor de peso)</p>
        <p className="text-xs text-visao-500">
          No lugar de uma célula de carga de verdade, aqui você declara o slot de prateleira e depois simula as
          leituras de peso que ela enviaria — cada variação de peso vira retirada/devolução na cesta virtual.
        </p>
        <label className={rotulo}>Nome / localização</label>
        <input name="nome" required className={campo} placeholder="Ex: Prateleira A1" />
        <label className={rotulo}>Produto</label>
        <select name="produto_id" required className={campo}>
          <option value="">Selecione…</option>
          {produtos.map((p) => (
            <option key={p.id} value={p.id} disabled={!p.peso_unitario_g}>
              {p.nome}{!p.peso_unitario_g ? ' (sem peso unitário)' : ''}
            </option>
          ))}
        </select>
        <label className={rotulo}>Unidades já na prateleira</label>
        <input name="unidades_iniciais" type="number" min={0} defaultValue={0} className={campo} />
        <button type="submit" disabled={enviando} className={botao}>{enviando ? 'Cadastrando…' : 'Cadastrar prateleira'}</button>
        {msg && <Mensagem {...msg} />}
      </form>

      <div className={`${cartao} max-h-[32rem] overflow-y-auto`}>
        <p className="font-display text-base font-semibold text-visao-950">Prateleiras cadastradas</p>
        <ul className="mt-3 space-y-3 text-sm">
          {lista.map((pr) => (
            <li key={pr.id} className="rounded-lg border border-visao-100 px-3 py-2">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <p className="font-medium text-visao-950">{pr.nome}</p>
                  <p className="text-xs text-visao-400">{pr.produto.nome} · {pr.peso_atual_g.toFixed(0)} g na prateleira</p>
                </div>
                <button type="button" className={botaoPerigo} onClick={() => excluir(pr)}>Excluir</button>
              </div>
              <div className="mt-2 flex items-center gap-2">
                <input
                  type="number"
                  step="0.1"
                  placeholder="novo peso (g)"
                  className="w-32 rounded border border-visao-200 px-1.5 py-1 text-right font-mono text-xs"
                  value={novasLeituras[pr.id] ?? ''}
                  onChange={(e) => setNovasLeituras((v) => ({ ...v, [pr.id]: e.target.value }))}
                />
                <button type="button" className={botaoSecundario} onClick={() => enviarLeitura(pr)}>📡 Simular leitura</button>
              </div>
              {avisos[pr.id] && (
                <p className={`mt-2 text-xs ${avisos[pr.id].startsWith('✅') ? 'text-emerald-600' : 'text-alerta-600'}`}>{avisos[pr.id]}</p>
              )}
            </li>
          ))}
          {!lista.length && <p className="text-xs text-visao-400">Nenhuma prateleira ainda.</p>}
        </ul>
      </div>
    </div>
  )
}

// ---------- Simular loja (o "kiosk") ----------

function SecaoSimularLoja() {
  const [produtos, setProdutos] = useState<Produto[]>([])
  const [sessao, setSessao] = useState<Sessao | null>(null)
  const [pagamentos, setPagamentos] = useState<Record<number, number>>({})
  const [resultado, setResultado] = useState<{ divergencias: Divergencia[] } | null>(null)
  const [msg, setMsg] = useState<{ texto: string; tipo: 'ok' | 'erro' } | null>(null)

  useEffect(() => { listarProdutos().then(setProdutos).catch(() => {}) }, [])

  async function iniciar() {
    setResultado(null)
    setMsg(null)
    try {
      const nova = await iniciarSessao()
      setSessao(nova)
      setPagamentos({})
    } catch (err) {
      setMsg({ texto: mensagemErro(err), tipo: 'erro' })
    }
  }

  async function recarregarSessao(id: number) {
    const atualizada = await obterSessao(id)
    setSessao(atualizada)
    listarProdutos().then(setProdutos).catch(() => {})
  }

  async function detectar(produto: Produto, tipo: 'RETIRADA' | 'DEVOLUCAO') {
    if (!sessao) return
    try {
      await simularDeteccao(sessao.id, produto.id, 1, tipo)
      await recarregarSessao(sessao.id)
    } catch (err) {
      setMsg({ texto: mensagemErro(err), tipo: 'erro' })
    }
  }

  async function pagar() {
    if (!sessao) return
    try {
      const itens = sessao.itens.map((item) => ({
        produto_id: item.produto_id,
        quantidade_paga: pagamentos[item.produto_id] ?? item.quantidade_detectada,
      }))
      const r = await pagarSessao(sessao.id, itens)
      setSessao(r.sessao)
      setResultado({ divergencias: r.divergencias })
      setMsg({ texto: 'Pagamento registrado!', tipo: 'ok' })
      listarProdutos().then(setProdutos).catch(() => {})
    } catch (err) {
      setMsg({ texto: mensagemErro(err), tipo: 'erro' })
    }
  }

  async function cancelar() {
    if (!sessao) return
    try {
      await cancelarSessao(sessao.id)
      setSessao(null)
      listarProdutos().then(setProdutos).catch(() => {})
    } catch (err) {
      setMsg({ texto: mensagemErro(err), tipo: 'erro' })
    }
  }

  if (!sessao) {
    return (
      <div className={`${cartao} max-w-md`}>
        <p className="font-display text-lg font-semibold text-visao-950">Simular um cliente na loja</p>
        <p className="mt-1 text-sm text-visao-500">
          Em vez de uma câmera de verdade, você mesma clica nos produtos pra simular o que a IA "veria" —
          retirando e devolvendo itens, igual um cliente de verdade faria.
        </p>
        <button type="button" onClick={iniciar} className={`${botaoAccent} mt-4`}>▶ Iniciar sessão de compra</button>
        {msg && <div className="mt-3"><Mensagem {...msg} /></div>}
      </div>
    )
  }

  return (
    <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr]">
      <div className={cartao}>
        <div className="flex items-center justify-between">
          <p className="font-display text-base font-semibold text-visao-950">Prateleiras — clique pra simular</p>
          <span className="font-mono text-xs text-visao-400">sessão {sessao.codigo}</span>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
          {produtos.map((p) => (
            <div key={p.id} className="rounded-xl border border-visao-100 p-3 text-center">
              {p.foto_referencia_b64 ? (
                <img src={p.foto_referencia_b64} alt={p.nome} className="mx-auto h-14 w-14 rounded-lg object-cover" />
              ) : (
                <p className="text-2xl">📦</p>
              )}
              <p className="mt-1 text-xs font-medium text-visao-900">{p.nome}</p>
              <p className="text-[11px] text-visao-400">{p.quantidade_estoque} disponíveis</p>
              <div className="mt-2 flex justify-center gap-1.5">
                <button type="button" disabled={p.quantidade_estoque < 1} onClick={() => detectar(p, 'RETIRADA')} className={botaoAccent + ' !px-2 !py-1 text-[11px]'}>
                  Retirar
                </button>
                <button type="button" onClick={() => detectar(p, 'DEVOLUCAO')} className={botaoSecundario}>
                  Devolver
                </button>
              </div>
            </div>
          ))}
        </div>
        <p className="mt-4 rounded-lg bg-visao-50 px-3 py-2 text-[11px] text-visao-500">
          💡 Pra simular o cenário do documento (dois produtos, um escondido atrás do outro): clique 2x em
          "Retirar" no mesmo produto, mas na hora de pagar, deixe o valor pago como se fosse só 1.
        </p>
      </div>

      <div className={cartao}>
        <p className="font-display text-base font-semibold text-visao-950">Cesta virtual</p>
        {sessao.itens.length === 0 && <p className="mt-2 text-sm text-visao-400">Nenhum produto detectado ainda.</p>}
        <ul className="mt-3 space-y-2">
          {sessao.itens.map((item) => (
            <li key={item.produto_id} className="flex items-center justify-between rounded-lg border border-visao-100 px-3 py-2 text-sm">
              <span>{item.produto.nome}</span>
              <span className="flex items-center gap-2">
                <span className="font-mono text-xs text-visao-500">detectado: {item.quantidade_detectada}</span>
                <input
                  type="number"
                  min={0}
                  className="w-16 rounded border border-visao-200 px-1.5 py-0.5 text-right font-mono text-xs"
                  value={pagamentos[item.produto_id] ?? item.quantidade_detectada}
                  onChange={(e) => setPagamentos((p) => ({ ...p, [item.produto_id]: Number(e.target.value) }))}
                />
              </span>
            </li>
          ))}
        </ul>

        <div className="mt-4 flex gap-2">
          <button type="button" onClick={pagar} disabled={!sessao.itens.length} className={botaoAccent}>💳 Pagar</button>
          <button type="button" onClick={cancelar} className={botaoSecundario}>Cancelar sessão</button>
          <button type="button" onClick={iniciar} className={botaoSecundario}>Nova sessão</button>
        </div>
        {msg && <div className="mt-3"><Mensagem {...msg} /></div>}

        {resultado && (
          <div className="mt-4 rounded-lg border border-visao-100 p-3">
            <p className="text-xs font-semibold text-visao-900">Total pago: R$ {(sessao.valor_total ?? 0).toFixed(2)}</p>
            {resultado.divergencias.length === 0 ? (
              <p className="mt-1 text-xs text-emerald-600">✅ Nenhuma divergência — tudo bateu certinho.</p>
            ) : (
              <div className="mt-2 space-y-1">
                {resultado.divergencias.map((d) => (
                  <p key={d.produto_nome} className="rounded bg-alerta-100 px-2 py-1 text-xs text-alerta-600">
                    ⚠️ {d.produto_nome}: IA detectou {d.quantidade_detectada}, pago {d.quantidade_paga}
                  </p>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

// ---------- Sessões (histórico) ----------

const STATUS_LABEL: Record<StatusSessao, string> = { EM_ANDAMENTO: 'Em andamento', PAGA: 'Paga', CANCELADA: 'Cancelada' }
const STATUS_TOM: Record<StatusSessao, string> = {
  EM_ANDAMENTO: 'bg-scan-500/15 text-visao-700',
  PAGA: 'bg-emerald-100 text-emerald-700',
  CANCELADA: 'bg-red-100 text-red-700',
}

function SecaoSessoes() {
  const [lista, setLista] = useState<Sessao[]>([])
  const [erro, setErro] = useState('')

  useEffect(() => {
    listarSessoes().then(setLista).catch((e) => setErro(mensagemErro(e)))
  }, [])

  if (erro) return <p className="text-sm text-red-600">{erro}</p>

  return (
    <div className={cartao}>
      <p className="font-display text-base font-semibold text-visao-950">Histórico de sessões</p>
      <ul className="mt-3 space-y-2 text-sm">
        {lista.map((s) => {
          const temDivergencia = s.itens.some((i) => i.quantidade_paga !== null && i.quantidade_paga !== i.quantidade_detectada)
          return (
            <li key={s.id} className="rounded-lg border border-visao-100 px-3 py-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-mono text-xs text-visao-400">{s.codigo}</p>
                  <p className="text-xs text-visao-500">{s.itens.length} produto(s) {s.valor_total != null && `· R$ ${s.valor_total.toFixed(2)}`}</p>
                </div>
                <span className="flex items-center gap-2">
                  {temDivergencia && <span className="rounded-full bg-alerta-100 px-2 py-1 text-[11px] font-semibold text-alerta-600">⚠️ divergência</span>}
                  <span className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${STATUS_TOM[s.status]}`}>{STATUS_LABEL[s.status]}</span>
                </span>
              </div>
            </li>
          )
        })}
        {!lista.length && <p className="text-xs text-visao-400">Nenhuma sessão ainda.</p>}
      </ul>
    </div>
  )
}

// ---------- Reconhecimento por foto ----------

function SecaoReconhecimento() {
  const [preview, setPreview] = useState<string | null>(null)
  const [resultados, setResultados] = useState<ResultadoReconhecimento[] | null>(null)
  const [msg, setMsg] = useState<{ texto: string; tipo: 'ok' | 'erro' } | null>(null)
  const [testando, setTestando] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  async function testar(arquivo: File) {
    setTestando(true)
    setMsg(null)
    setResultados(null)
    try {
      const base64 = await arquivoParaBase64(arquivo)
      setPreview(base64)
      const resposta = await reconhecerProduto(base64)
      setResultados(resposta.melhores)
      if (!resposta.melhores.length) {
        setMsg({ texto: 'Nenhum produto tem foto de referência cadastrada ainda — cadastre em "Produtos" primeiro.', tipo: 'erro' })
      }
    } catch (err) {
      setMsg({ texto: mensagemErro(err), tipo: 'erro' })
    } finally {
      setTestando(false)
    }
  }

  return (
    <div className="grid gap-5 md:grid-cols-2">
      <div className={`${cartao} flex flex-col gap-3`}>
        <p className="font-display text-base font-semibold text-visao-950">Testar reconhecimento</p>
        <p className="text-xs text-visao-500">
          Envie uma foto e o sistema compara com as fotos de referência cadastradas em cada produto (aba "Produtos") — por
          cor da embalagem, não é ainda um modelo de IA treinado (isso depende de fotos reais de prateleira, Marco 3).
        </p>
        <input
          ref={inputRef}
          type="file"
          accept="image/*"
          className="hidden"
          onChange={(e) => { const arquivo = e.target.files?.[0]; if (arquivo) testar(arquivo); e.target.value = '' }}
        />
        <button type="button" disabled={testando} className={botaoAccent} onClick={() => inputRef.current?.click()}>
          {testando ? 'Analisando…' : '📷 Escolher foto pra testar'}
        </button>
        {preview && <img src={preview} alt="Foto enviada" className="mt-1 h-40 w-40 rounded-lg border border-visao-100 object-cover" />}
        {msg && <Mensagem {...msg} />}
      </div>

      <div className={cartao}>
        <p className="font-display text-base font-semibold text-visao-950">Resultado</p>
        {!resultados && <p className="mt-3 text-xs text-visao-400">Envie uma foto pra ver os produtos mais parecidos.</p>}
        {resultados && (
          <ul className="mt-3 space-y-2 text-sm">
            {resultados.map((r, i) => (
              <li key={r.produto_id} className={`rounded-lg border px-3 py-2 ${i === 0 ? 'border-scan-500 bg-scan-500/5' : 'border-visao-100'}`}>
                <div className="flex items-center justify-between">
                  <p className="font-medium text-visao-950">{i === 0 ? '🎯 ' : ''}{r.nome}</p>
                  <span className="font-mono text-xs text-visao-500">{(r.similaridade * 100).toFixed(0)}% parecido</span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
