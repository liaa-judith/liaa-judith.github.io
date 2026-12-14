import { useEffect, useState } from 'react'
import { type CestaCliente, entrarNaLoja, pagarCesta, pegarOuDevolver, produtosDaLoja } from '../api'
import type { Produto } from '../types'

// Demonstracao guiada (sem login): o visitante faz o papel do cliente da loja autonoma.
// 1) pega produtos na prateleira (na loja real quem "pega" e a camera com YOLO; aqui e um clique),
// 2) a cesta se atualiza sozinha, 3) escolhe a forma de pagamento e finaliza.
// Endereco: /#/demo. Tudo ficticio.

const moeda = (v: number) => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })

function emoji(nome: string): string {
  const n = nome.toLowerCase()
  if (n.includes('batata')) return '🍟'
  if (n.includes('refrigerante')) return '🥤'
  if (n.includes('água') || n.includes('agua')) return '💧'
  if (n.includes('chocolate')) return '🍫'
  if (n.includes('salgadinho')) return '🌽'
  if (n.includes('biscoito')) return '🍪'
  if (n.includes('energ')) return '⚡'
  if (n.includes('chiclete')) return '🫧'
  return '📦'
}

type Etapa = 'escolher' | 'pagamento' | 'pronto'
type Forma = 'pix' | 'cartao'

export function DemoLoja() {
  const [produtos, setProdutos] = useState<Produto[]>([])
  const [cesta, setCesta] = useState<CestaCliente | null>(null)
  const [etapa, setEtapa] = useState<Etapa>('escolher')
  const [forma, setForma] = useState<Forma>('pix')
  const [processando, setProcessando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  const comecar = async () => {
    setErro(null)
    setEtapa('escolher')
    setCesta(await entrarNaLoja(1))
    setProdutos(await produtosDaLoja())
  }
  useEffect(() => { comecar().catch((e) => setErro(String(e.message ?? e))) }, [])

  const mexer = async (p: Produto, tipo: 'RETIRADA' | 'DEVOLUCAO') => {
    if (!cesta) return
    setErro(null)
    try {
      setCesta(await pegarOuDevolver(cesta.codigo, p.id, tipo))
      setProdutos(await produtosDaLoja())
    } catch (e) {
      setErro(e instanceof Error ? e.message : 'Algo deu errado.')
    }
  }

  const pagar = async () => {
    if (!cesta) return
    setProcessando(true)
    await new Promise((r) => setTimeout(r, 1400))
    try {
      setCesta(await pagarCesta(cesta.codigo))
      setEtapa('pronto')
    } catch (e) {
      setErro(e instanceof Error ? e.message : 'Algo deu errado.')
    } finally {
      setProcessando(false)
    }
  }

  const qtd = (id: number) => cesta?.itens.find((i) => i.produto_id === id)?.quantidade ?? 0
  const passos: [Etapa, string][] = [['escolher', '1 · Escolher'], ['pagamento', '2 · Pagar'], ['pronto', '3 · Pronto']]

  return (
    <div className="min-h-screen bg-visao-950 text-white">
      <div className="mx-auto max-w-5xl px-4 pb-10 pt-5">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-scan-500/15 text-lg">🛒</span>
            <div>
              <p className="font-display text-base font-semibold leading-tight">SmartStock Vision · Loja Demo</p>
              <p className="text-[11px] uppercase tracking-[0.14em] text-visao-100/50">Pegou, levou · sem caixa</p>
            </div>
          </div>
          <ol className="flex gap-1.5 text-xs">
            {passos.map(([id, rotulo]) => (
              <li key={id} className={`rounded-full px-3 py-1 ${etapa === id ? 'bg-scan-500 font-semibold text-visao-950' : 'bg-visao-800 text-visao-100/60'}`}>{rotulo}</li>
            ))}
          </ol>
        </header>

        {erro && <p role="alert" className="mt-4 rounded-xl border border-red-400/30 bg-red-500/10 px-3.5 py-2.5 text-sm text-red-200">{erro}</p>}

        <div className="mt-5 grid gap-5 md:grid-cols-[1.4fr_1fr]">
          {/* Prateleira */}
          <section className="rounded-3xl border border-visao-700 bg-visao-900/80 p-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="font-display text-lg font-semibold">Prateleira da loja</h2>
                <p className="text-xs text-visao-100/60">
                  {etapa === 'escolher'
                    ? 'Toque em “Pegar” como se tirasse o produto da prateleira. Na loja real, a câmera com IA (YOLO) percebe isso sozinha.'
                    : 'Compra em andamento.'}
                </p>
              </div>
              <span className="shrink-0 rounded-full bg-scan-500/15 px-2.5 py-1 text-[11px] text-scan-400">📷 câmera simulada</span>
            </div>
            <ul className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
              {produtos.map((p) => (
                <li key={p.id} className={`rounded-2xl border p-3 transition ${qtd(p.id) > 0 ? 'border-scan-500 bg-scan-500/10' : 'border-visao-700 bg-visao-950/50'}`}>
                  <p className="text-3xl">{emoji(p.nome)}</p>
                  <p className="mt-1 line-clamp-2 min-h-[2.5rem] text-sm font-medium leading-tight">{p.nome}</p>
                  <p className="font-mono text-sm text-scan-400">{moeda(p.preco)}</p>
                  <p className="text-[11px] text-visao-100/40">{p.quantidade_estoque} na prateleira</p>
                  <div className="mt-2 flex gap-1.5">
                    <button onClick={() => mexer(p, 'RETIRADA')} disabled={etapa !== 'escolher' || p.quantidade_estoque === 0}
                      className="flex-1 rounded-lg bg-scan-500 py-1.5 text-xs font-semibold text-visao-950 hover:bg-scan-400 disabled:opacity-30">Pegar</button>
                    <button onClick={() => mexer(p, 'DEVOLUCAO')} disabled={etapa !== 'escolher' || qtd(p.id) === 0}
                      className="rounded-lg border border-visao-600 px-2.5 py-1.5 text-xs hover:bg-visao-800 disabled:opacity-30" title="Devolver">↩</button>
                  </div>
                </li>
              ))}
            </ul>
          </section>

          {/* Celular do cliente */}
          <section className="rounded-3xl border border-visao-700 bg-visao-900/80 p-4">
            <p className="text-[11px] uppercase tracking-wide text-visao-100/50">No celular do cliente</p>
            {cesta && etapa !== 'pronto' && (
              <>
                <div className="mt-1 flex items-center justify-between">
                  <p className="font-display text-lg font-semibold">Sua cesta</p>
                  <p className="font-mono text-xs tracking-widest text-visao-100/60">{cesta.codigo}</p>
                </div>

                {etapa === 'escolher' && (
                  <>
                    {cesta.itens.length === 0 ? (
                      <div className="mt-3 rounded-2xl border border-dashed border-visao-600 px-4 py-10 text-center text-sm text-visao-100/60">
                        <p className="text-3xl">🧺</p>
                        <p className="mt-2">Cesta vazia. Pegue um produto na prateleira.</p>
                      </div>
                    ) : (
                      <ul className="mt-3 space-y-2">
                        {cesta.itens.map((i) => (
                          <li key={i.produto_id} className="flex items-center justify-between rounded-xl border border-visao-700 bg-visao-950/50 px-3 py-2">
                            <div className="min-w-0">
                              <p className="truncate text-sm">{emoji(i.nome)} {i.nome}</p>
                              <p className="text-xs text-visao-100/60">{i.quantidade} × {moeda(i.preco)}</p>
                            </div>
                            <p className="font-mono text-sm">{moeda(i.subtotal)}</p>
                          </li>
                        ))}
                      </ul>
                    )}
                    {cesta.eventos_recentes.length > 0 && (
                      <ul className="mt-3 space-y-0.5 text-[11px] text-visao-100/50">
                        {cesta.eventos_recentes.slice(0, 3).map((e, i) => (
                          <li key={i}>{e.tipo === 'RETIRADA' ? '➕ A câmera viu você pegar' : '↩️ A câmera viu você devolver'} {e.produto_nome}</li>
                        ))}
                      </ul>
                    )}
                    <div className="mt-4 flex items-end justify-between border-t border-visao-700 pt-3">
                      <p className="text-sm text-visao-100/60">{cesta.total_unidades} {cesta.total_unidades === 1 ? 'item' : 'itens'}</p>
                      <p className="font-display text-2xl font-semibold">{moeda(cesta.total)}</p>
                    </div>
                    <button onClick={() => setEtapa('pagamento')} disabled={cesta.total_unidades === 0}
                      className="mt-3 w-full rounded-2xl bg-scan-500 py-3.5 text-sm font-semibold text-visao-950 hover:bg-scan-400 disabled:opacity-40">
                      Ir para o pagamento
                    </button>
                  </>
                )}

                {etapa === 'pagamento' && (
                  <>
                    <p className="mt-2 text-sm text-visao-100/70">Escolha como pagar. Total: <strong className="text-white">{moeda(cesta.total)}</strong></p>
                    <div className="mt-3 grid grid-cols-2 gap-2">
                      {([['pix', '⚡ Pix'], ['cartao', '💳 Cartão']] as [Forma, string][]).map(([id, rotulo]) => (
                        <button key={id} onClick={() => setForma(id)}
                          className={`rounded-xl border py-3 text-sm font-medium transition ${forma === id ? 'border-scan-500 bg-scan-500/15 text-scan-400' : 'border-visao-700 hover:bg-visao-800'}`}>{rotulo}</button>
                      ))}
                    </div>
                    {forma === 'pix' ? (
                      <div className="mt-3 rounded-2xl bg-white p-4 text-center text-visao-950">
                        <div className="mx-auto grid h-28 w-28 grid-cols-8 gap-px">
                          {Array.from({ length: 64 }, (_, i) => <span key={i} className={((i * 7 + (i >> 3) * 3) % 5 < 2 || [0, 1, 8, 9, 6, 7, 14, 15, 48, 49, 56, 57].includes(i)) ? 'bg-visao-950' : 'bg-white'} />)}
                        </div>
                        <p className="mt-2 text-xs">QR Code Pix (exemplo)</p>
                      </div>
                    ) : (
                      <div className="mt-3 space-y-2 rounded-2xl border border-visao-700 bg-visao-950/50 p-4 text-sm">
                        <p className="font-mono tracking-widest text-visao-100/70">•••• •••• •••• 4242</p>
                        <p className="text-xs text-visao-100/50">Cartão de exemplo · crédito à vista</p>
                      </div>
                    )}
                    <button onClick={pagar} disabled={processando}
                      className="mt-3 w-full rounded-2xl bg-scan-500 py-3.5 text-sm font-semibold text-visao-950 hover:bg-scan-400 disabled:opacity-60">
                      {processando ? 'Processando…' : `Pagar ${moeda(cesta.total)}`}
                    </button>
                    <button onClick={() => setEtapa('escolher')} disabled={processando} className="mt-1 w-full py-2 text-xs text-visao-100/60 hover:text-white">← Voltar para a cesta</button>
                    <p className="mt-1 text-center text-[11px] text-visao-100/40">Pagamento simulado. Nenhuma cobrança real.</p>
                  </>
                )}
              </>
            )}

            {cesta && etapa === 'pronto' && (
              <div className="mt-2 text-center">
                <p className="text-4xl">✅</p>
                <h2 className="mt-1 font-display text-xl font-semibold">Pagamento aprovado!</h2>
                <p className="text-sm text-visao-100/60">Pode sair da loja. Sem fila, sem caixa.</p>
                <ul className="mt-4 space-y-1 border-t border-visao-700 pt-3 text-left text-sm">
                  {cesta.itens.map((i) => (
                    <li key={i.produto_id} className="flex justify-between"><span>{i.quantidade}× {i.nome}</span><span className="font-mono">{moeda(i.subtotal)}</span></li>
                  ))}
                </ul>
                <p className="mt-3 flex justify-between border-t border-visao-700 pt-3 font-display text-lg font-semibold"><span>Total ({forma === 'pix' ? 'Pix' : 'Cartão'})</span><span>{moeda(cesta.total)}</span></p>
                <button onClick={() => comecar()} className="mt-4 w-full rounded-xl border border-visao-600 py-3 text-sm font-medium hover:bg-visao-800">Fazer outra compra</button>
              </div>
            )}
          </section>
        </div>
        <p className="mt-6 text-center text-[11px] text-visao-100/40">Demonstração com dados fictícios · SmartStock Vision · Laboratório de IA</p>
      </div>
    </div>
  )
}
