// Modo DEMONSTRACAO (VITE_DEMO=1): simula a API dentro do navegador, sem servidor.
// Os dados ficam no localStorage, entao o painel e a tela do cliente (em abas diferentes) enxergam a mesma loja.
// Tudo e ficticio. A API real (FastAPI) continua em backend/.

const CHAVE = 'ssv_demo_db'

interface P { id: number; nome: string; categoria: string | null; preco: number; quantidade_estoque: number; estoque_minimo: number; peso_unitario_g: number | null; ativo: boolean; tem_foto_referencia: boolean; foto_referencia_b64: string | null }
interface Ev { id: number; produto_id: number; tipo: 'RETIRADA' | 'DEVOLUCAO'; quantidade: number; fonte: string; observacao: string | null; data_hora: string }
interface S { id: number; codigo: string; status: 'EM_ANDAMENTO' | 'PAGA' | 'CANCELADA'; valor_total: number | null; created_at: string; pago_em: string | null; itens: { produto_id: number; quantidade_detectada: number; quantidade_paga: number | null }[]; eventos: Ev[] }
interface Pr { id: number; nome: string; produto_id: number; peso_atual_g: number }
interface DB { seq: number; produtos: P[]; sessoes: S[]; prateleiras: Pr[]; divergenciasHoje: number }

const SEED: [string, string, number, number, number][] = [
  ['Batata frita 100g', 'Snacks', 8.5, 40, 100],
  ['Refrigerante lata 350ml', 'Bebidas', 5, 60, 350],
  ['Água mineral 500ml', 'Bebidas', 3, 80, 500],
  ['Chocolate ao leite 90g', 'Doces', 7, 35, 90],
  ['Salgadinho de milho 90g', 'Snacks', 6.5, 30, 90],
  ['Biscoito recheado 130g', 'Doces', 4.5, 50, 130],
  ['Energético lata 250ml', 'Bebidas', 9, 25, 250],
  ['Chiclete', 'Doces', 2, 100, 15],
]

function novo(): DB {
  return {
    seq: 100,
    produtos: SEED.map(([nome, categoria, preco, q, peso], i) => ({
      id: i + 1, nome, categoria, preco, quantidade_estoque: q, estoque_minimo: 10, peso_unitario_g: peso, ativo: true, tem_foto_referencia: false, foto_referencia_b64: null,
    })),
    sessoes: [],
    prateleiras: [
      { id: 1, nome: 'Prateleira A1', produto_id: 2, peso_atual_g: 350 * 12 },
      { id: 2, nome: 'Prateleira A2', produto_id: 1, peso_atual_g: 100 * 10 },
    ],
    divergenciasHoje: 0,
  }
}

function ler(): DB {
  try {
    const bruto = localStorage.getItem(CHAVE)
    if (bruto) return JSON.parse(bruto) as DB
  } catch { /* usa dados novos */ }
  const db = novo()
  gravar(db)
  return db
}
function gravar(db: DB) { localStorage.setItem(CHAVE, JSON.stringify(db)) }

const agora = () => new Date().toISOString()
const eHoje = (iso: string | null) => !!iso && new Date(iso).toDateString() === new Date().toDateString()
const json = (corpo: unknown, status = 200) => new Response(status === 204 ? null : JSON.stringify(corpo), { status, headers: { 'Content-Type': 'application/json' } })
const erro = (status: number, detail: string) => json({ detail }, status)

function codigo(db: DB): string {
  const letras = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
  let c = ''
  do { c = 'SS-' + Array.from({ length: 6 }, () => letras[Math.floor(Math.random() * letras.length)]).join('') } while (db.sessoes.some((s) => s.codigo === c))
  return c
}

const prod = (db: DB, id: number) => db.produtos.find((p) => p.id === id)!
const sessaoOut = (db: DB, s: S) => ({ ...s, itens: s.itens.map((i) => ({ ...i, produto: prod(db, i.produto_id) })) })
const prateleiraOut = (db: DB, p: Pr) => ({ ...p, produto: prod(db, p.produto_id) })

function detectar(db: DB, s: S, produtoId: number, quantidade: number, tipo: 'RETIRADA' | 'DEVOLUCAO', fonte: string, obs: string | null = null): string | null {
  const p = db.produtos.find((x) => x.id === produtoId)
  if (!p) return 'Produto não encontrado.'
  let item = s.itens.find((i) => i.produto_id === produtoId)
  if (tipo === 'RETIRADA') {
    if (p.quantidade_estoque < quantidade) return `Estoque insuficiente de ${p.nome}.`
    p.quantidade_estoque -= quantidade
    if (!item) { item = { produto_id: produtoId, quantidade_detectada: 0, quantidade_paga: null }; s.itens.push(item) }
    item.quantidade_detectada += quantidade
  } else {
    if (!item || item.quantidade_detectada < quantidade) return 'Não dá para devolver mais do que foi retirado.'
    item.quantidade_detectada -= quantidade
    p.quantidade_estoque += quantidade
  }
  s.eventos.push({ id: ++db.seq, produto_id: produtoId, tipo, quantidade, fonte, observacao: obs, data_hora: agora() })
  return null
}

function cesta(db: DB, s: S) {
  const itens = s.itens.filter((i) => i.quantidade_detectada > 0).map((i) => {
    const p = prod(db, i.produto_id)
    return { produto_id: p.id, nome: p.nome, preco: p.preco, quantidade: i.quantidade_detectada, subtotal: +(p.preco * i.quantidade_detectada).toFixed(2) }
  })
  return {
    codigo: s.codigo, status: s.status, loja: 'Loja Demo', itens,
    total: +itens.reduce((t, i) => t + i.subtotal, 0).toFixed(2), total_unidades: itens.reduce((t, i) => t + i.quantidade, 0),
    eventos_recentes: s.eventos.slice(-8).reverse().map((e) => ({ tipo: e.tipo, produto_nome: prod(db, e.produto_id).nome, quantidade: e.quantidade, data_hora: e.data_hora })),
    pago_em: s.pago_em,
  }
}

function pagar(db: DB, s: S, pagos: { produto_id: number; quantidade_paga: number }[]) {
  const divergencias: { produto_id: number; produto_nome: string; quantidade_detectada: number; quantidade_paga: number }[] = []
  for (const i of s.itens) {
    const paga = pagos.find((x) => x.produto_id === i.produto_id)?.quantidade_paga ?? 0
    i.quantidade_paga = paga
    if (paga !== i.quantidade_detectada) divergencias.push({ produto_id: i.produto_id, produto_nome: prod(db, i.produto_id).nome, quantidade_detectada: i.quantidade_detectada, quantidade_paga: paga })
  }
  s.status = 'PAGA'
  s.pago_em = agora()
  s.valor_total = +s.itens.reduce((t, i) => t + (i.quantidade_paga ?? 0) * prod(db, i.produto_id).preco, 0).toFixed(2)
  db.divergenciasHoje += divergencias.length
  return divergencias
}

function cancelar(db: DB, s: S) {
  for (const i of s.itens) { prod(db, i.produto_id).quantidade_estoque += i.quantidade_detectada }
  s.status = 'CANCELADA'
}

async function tratar(metodo: string, caminho: string, corpo: any): Promise<Response> {
  const db = ler()
  const [path, consulta] = caminho.split('?')
  let m: RegExpMatchArray | null

  if (path === '/api/v1/auth/login') {
    return corpo?.senha === 'demo1234' ? json({ access_token: 'demo' }) : erro(401, 'E-mail ou senha inválidos.')
  }
  if (path === '/api/v1/auth/register') return json({ access_token: 'demo' })
  if (path === '/api/v1/auth/me') return json({ id: 2, nome: 'Proprietário DEMO', email: 'proprietario@demo.smartstockvision.com', papel: 'PROPRIETARIO', ativo: true, empresa: { id: 1, nome: 'Loja Demo' } })

  if (path === '/api/v1/products' && metodo === 'GET') return json(db.produtos.filter((p) => p.ativo))
  if (path === '/api/v1/products' && metodo === 'POST') {
    const p: P = { id: ++db.seq, nome: corpo.nome, categoria: corpo.categoria ?? null, preco: Number(corpo.preco), quantidade_estoque: Number(corpo.quantidade_estoque ?? 0), estoque_minimo: Number(corpo.estoque_minimo ?? 10), peso_unitario_g: corpo.peso_unitario_g ?? null, ativo: true, tem_foto_referencia: false, foto_referencia_b64: null }
    db.produtos.push(p); gravar(db); return json(p, 201)
  }
  if (path === '/api/v1/products/recognize') {
    const ordem = [...db.produtos].sort(() => Math.random() - 0.5).slice(0, 3)
    return json({ melhores: ordem.map((p, i) => ({ produto_id: p.id, nome: p.nome, similaridade: +(0.92 - i * 0.18).toFixed(2) })) })
  }
  if ((m = path.match(/^\/api\/v1\/products\/(\d+)\/photo$/))) {
    const p = prod(db, +m[1]); p.foto_referencia_b64 = corpo.imagem_base64; p.tem_foto_referencia = true; gravar(db); return json(p)
  }
  if ((m = path.match(/^\/api\/v1\/products\/(\d+)$/))) {
    const p = db.produtos.find((x) => x.id === +m![1])
    if (!p) return erro(404, 'Produto não encontrado.')
    if (metodo === 'DELETE') { p.ativo = false; gravar(db); return json(null, 204) }
    Object.assign(p, corpo); gravar(db); return json(p)
  }

  if (path === '/api/v1/sessions' && metodo === 'GET') {
    const lista = db.sessoes.filter((s) => !consulta?.includes('apenas_em_andamento=true') || s.status === 'EM_ANDAMENTO')
    return json([...lista].reverse().map((s) => sessaoOut(db, s)))
  }
  if (path === '/api/v1/sessions' && metodo === 'POST') {
    const s: S = { id: ++db.seq, codigo: codigo(db), status: 'EM_ANDAMENTO', valor_total: null, created_at: agora(), pago_em: null, itens: [], eventos: [] }
    db.sessoes.push(s); gravar(db); return json(sessaoOut(db, s), 201)
  }
  if ((m = path.match(/^\/api\/v1\/sessions\/(\d+)(?:\/(detect|pay|cancel))?$/))) {
    const s = db.sessoes.find((x) => x.id === +m![1])
    if (!s) return erro(404, 'Sessão não encontrada.')
    const acao = m[2]
    if (!acao) return json(sessaoOut(db, s))
    if (s.status !== 'EM_ANDAMENTO') return erro(409, 'Esta compra já foi encerrada.')
    if (acao === 'detect') {
      const e = detectar(db, s, corpo.produto_id, corpo.quantidade, corpo.tipo, corpo.fonte ?? 'SIMULADO')
      if (e) return erro(400, e)
      gravar(db); return json(sessaoOut(db, s))
    }
    if (acao === 'pay') { const divergencias = pagar(db, s, corpo.itens ?? []); gravar(db); return json({ sessao: sessaoOut(db, s), divergencias }) }
    cancelar(db, s); gravar(db); return json(sessaoOut(db, s))
  }

  if (path === '/api/v1/dashboard') {
    return json({
      sessoes_em_andamento: db.sessoes.filter((s) => s.status === 'EM_ANDAMENTO').length,
      sessoes_pagas_hoje: db.sessoes.filter((s) => s.status === 'PAGA' && eHoje(s.pago_em)).length,
      faturamento_hoje: +db.sessoes.filter((s) => s.status === 'PAGA' && eHoje(s.pago_em)).reduce((t, s) => t + (s.valor_total ?? 0), 0).toFixed(2),
      divergencias_hoje: db.divergenciasHoje,
      produtos_em_baixa: db.produtos.filter((p) => p.ativo && p.quantidade_estoque <= p.estoque_minimo).map((p) => ({ produto_id: p.id, nome: p.nome, quantidade_estoque: p.quantidade_estoque, estoque_minimo: p.estoque_minimo })),
    })
  }

  if (path === '/api/v1/shelves' && metodo === 'GET') return json(db.prateleiras.map((p) => prateleiraOut(db, p)))
  if (path === '/api/v1/shelves' && metodo === 'POST') {
    const p: Pr = { id: ++db.seq, nome: corpo.nome, produto_id: corpo.produto_id, peso_atual_g: corpo.peso_atual_g }
    db.prateleiras.push(p); gravar(db); return json(prateleiraOut(db, p), 201)
  }
  if ((m = path.match(/^\/api\/v1\/shelves\/(\d+)(\/reading)?$/))) {
    const p = db.prateleiras.find((x) => x.id === +m![1])
    if (!p) return erro(404, 'Prateleira não encontrada.')
    if (metodo === 'DELETE') { db.prateleiras = db.prateleiras.filter((x) => x.id !== p.id); gravar(db); return json(null, 204) }
    const produto = prod(db, p.produto_id)
    const unidade = produto.peso_unitario_g ?? 0
    const diff = corpo.peso_atual_g - p.peso_atual_g
    const unidades = unidade > 0 ? Math.round(Math.abs(diff) / unidade) : 0
    p.peso_atual_g = corpo.peso_atual_g
    let evento: Ev | null = null
    let aviso: string | null = null
    if (unidades === 0) aviso = 'Variação de peso pequena demais para virar uma retirada.'
    else {
      const s = [...db.sessoes].reverse().find((x) => x.status === 'EM_ANDAMENTO')
      if (!s) aviso = 'Mudança de peso detectada, mas não há compra em andamento.'
      else {
        const e = detectar(db, s, produto.id, unidades, diff < 0 ? 'RETIRADA' : 'DEVOLUCAO', 'SENSOR_PESO', 'Sensor de peso da prateleira')
        if (e) aviso = e; else evento = s.eventos[s.eventos.length - 1]
      }
    }
    gravar(db); return json({ prateleira: prateleiraOut(db, p), evento, aviso })
  }

  // ---- tela do cliente ----
  if (path === '/api/v1/loja/produtos') return json(db.produtos.filter((p) => p.ativo))
  if ((m = path.match(/^\/api\/v1\/loja\/sessao\/([^/]+)\/detectar$/))) {
    const s = db.sessoes.find((x) => x.codigo === decodeURIComponent(m![1]).toUpperCase())
    if (!s) return erro(404, 'Código não encontrado.')
    if (s.status !== 'EM_ANDAMENTO') return erro(409, 'Esta compra já foi encerrada.')
    const e = detectar(db, s, corpo.produto_id, 1, corpo.tipo, 'CAMERA_REAL', 'Câmera da prateleira (simulada)')
    if (e) return erro(400, e)
    gravar(db); return json(cesta(db, s))
  }
  if (path === '/api/v1/loja/entrar') {
    const s: S = { id: ++db.seq, codigo: codigo(db), status: 'EM_ANDAMENTO', valor_total: null, created_at: agora(), pago_em: null, itens: [], eventos: [] }
    db.sessoes.push(s); gravar(db); return json(cesta(db, s))
  }
  if ((m = path.match(/^\/api\/v1\/loja\/sessao\/([^/]+)(?:\/(pagar|sair))?$/))) {
    const cod = decodeURIComponent(m[1]).toUpperCase()
    const s = db.sessoes.find((x) => x.codigo === cod)
    if (!s) return erro(404, 'Código não encontrado. Confira e tente de novo.')
    if (m[2] && s.status === 'EM_ANDAMENTO') {
      if (m[2] === 'pagar') pagar(db, s, s.itens.map((i) => ({ produto_id: i.produto_id, quantidade_paga: i.quantidade_detectada })))
      else cancelar(db, s)
      gravar(db)
    }
    return json(cesta(db, s))
  }

  return erro(404, 'Rota não existe na demonstração.')
}

export function ligarModoDemo() {
  const original = window.fetch.bind(window)
  window.fetch = async (entrada: RequestInfo | URL, opcoes?: RequestInit) => {
    const url = typeof entrada === 'string' ? entrada : entrada instanceof URL ? entrada.href : entrada.url
    const i = url.indexOf('/api/v1/')
    if (i < 0) return original(entrada, opcoes)
    let corpo: any = null
    try { corpo = opcoes?.body ? JSON.parse(String(opcoes.body)) : null } catch { corpo = null }
    return tratar((opcoes?.method ?? 'GET').toUpperCase(), url.slice(i), corpo)
  }
}
