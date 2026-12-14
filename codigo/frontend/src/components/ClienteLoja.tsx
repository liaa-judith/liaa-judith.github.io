import { useCallback, useEffect, useRef, useState } from 'react'
import { type CestaCliente, entrarNaLoja, pagarCesta, sairSemComprar, verCesta } from '../api'

// Tela do cliente ("pegou, levou"): abre no celular pelo QR da porta (/#/cliente?loja=1),
// mostra a cesta se atualizando sozinha enquanto a camera/IA registra o que ele pega ou devolve,
// e fecha a compra com um toque. Sem login: quem identifica a compra e o codigo SS-XXXXXX.

const CHAVE_CODIGO = 'ssv_cliente_codigo'
const moeda = (v: number) => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
// A API manda a hora em UTC sem o "Z" no fim; sem ele o navegador entenderia como hora local.
const comoUtc = (iso: string) => (/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`)
const hora = (iso: string) => new Date(comoUtc(iso)).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })

function parametroDaUrl(nome: string): string | null {
  const consulta = window.location.hash.split('?')[1] ?? ''
  return new URLSearchParams(consulta).get(nome)
}

export function ClienteLoja() {
  const [cesta, setCesta] = useState<CestaCliente | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const [codigoDigitado, setCodigoDigitado] = useState('')
  const [novoItem, setNovoItem] = useState<number | null>(null)
  const quantidadesAnteriores = useRef<Record<number, number>>({})

  const guardar = useCallback((nova: CestaCliente) => {
    // Destaca por um instante o produto que acabou de entrar na cesta.
    const anteriores = quantidadesAnteriores.current
    const mudou = nova.itens.find((i) => (anteriores[i.produto_id] ?? 0) < i.quantidade)
    quantidadesAnteriores.current = Object.fromEntries(nova.itens.map((i) => [i.produto_id, i.quantidade]))
    if (mudou) {
      setNovoItem(mudou.produto_id)
      window.setTimeout(() => setNovoItem(null), 1600)
    }
    setCesta(nova)
  }, [])

  // Ao abrir: retoma a compra em andamento deste aparelho, ou entra na loja pelo QR (?loja=ID).
  useEffect(() => {
    const salvo = localStorage.getItem(CHAVE_CODIGO)
    const lojaId = Number(parametroDaUrl('loja'))
    const codigoNaUrl = parametroDaUrl('codigo')
    const iniciar = async () => {
      try {
        if (codigoNaUrl) {
          localStorage.setItem(CHAVE_CODIGO, codigoNaUrl.toUpperCase())
          guardar(await verCesta(codigoNaUrl))
        } else if (salvo) {
          const existente = await verCesta(salvo).catch(() => null)
          if (existente && existente.status === 'EM_ANDAMENTO') guardar(existente)
          else if (lojaId) await entrar(lojaId)
        } else if (lojaId) {
          await entrar(lojaId)
        }
      } catch (e) {
        setErro(e instanceof Error ? e.message : 'Não foi possível abrir a loja.')
      }
    }
    const entrar = async (id: number) => {
      const nova = await entrarNaLoja(id)
      localStorage.setItem(CHAVE_CODIGO, nova.codigo)
      guardar(nova)
    }
    void iniciar()
  }, [guardar])

  // Atualiza a cesta a cada 2 s enquanto a compra esta aberta.
  useEffect(() => {
    if (!cesta || cesta.status !== 'EM_ANDAMENTO') return
    const timer = window.setInterval(() => {
      verCesta(cesta.codigo).then(guardar).catch(() => undefined)
    }, 2000)
    return () => window.clearInterval(timer)
  }, [cesta, guardar])

  const executar = async (acao: () => Promise<CestaCliente>) => {
    setOcupado(true)
    setErro(null)
    try {
      guardar(await acao())
    } catch (e) {
      setErro(e instanceof Error ? e.message : 'Algo deu errado.')
    } finally {
      setOcupado(false)
    }
  }

  const novaCompra = () => {
    localStorage.removeItem(CHAVE_CODIGO)
    quantidadesAnteriores.current = {}
    setCesta(null)
    const lojaId = Number(parametroDaUrl('loja'))
    if (lojaId) void executar(async () => {
      const nova = await entrarNaLoja(lojaId)
      localStorage.setItem(CHAVE_CODIGO, nova.codigo)
      return nova
    })
  }

  const usarCodigo = () => executar(async () => {
    const nova = await verCesta(codigoDigitado)
    localStorage.setItem(CHAVE_CODIGO, nova.codigo)
    return nova
  })

  return (
    <div className="min-h-screen bg-visao-950 text-white">
      <div className="mx-auto flex min-h-screen w-full max-w-md flex-col px-4 pb-8 pt-5">
        <header className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-scan-500/15 text-lg">🛒</span>
          <div>
            <p className="font-display text-base font-semibold leading-tight">{cesta?.loja ?? 'SmartStock Vision'}</p>
            <p className="text-[11px] uppercase tracking-[0.14em] text-visao-100/50">Pegou, levou · sem caixa</p>
          </div>
        </header>

        {erro && (
          <p role="alert" className="mt-4 rounded-xl border border-red-400/30 bg-red-500/10 px-3.5 py-2.5 text-sm text-red-200">{erro}</p>
        )}

        {!cesta && (
          <section className="mt-10 rounded-3xl border border-visao-700 bg-visao-900/80 p-6">
            <h1 className="font-display text-xl font-semibold">Bem-vindo(a)!</h1>
            <p className="mt-2 text-sm text-visao-100/70">
              Escaneie o QR Code da porta para entrar, ou digite o código da sua compra.
            </p>
            <label className="mt-5 block text-[11px] font-medium uppercase tracking-wide text-visao-100/50" htmlFor="codigo">Código da compra</label>
            <input
              id="codigo" value={codigoDigitado} onChange={(e) => setCodigoDigitado(e.target.value.toUpperCase())}
              placeholder="SS-XXXXXX" autoCapitalize="characters"
              className="mt-1 w-full rounded-xl border border-visao-600 bg-visao-950/60 px-3.5 py-3 font-mono text-lg tracking-widest text-white placeholder:text-visao-100/30 focus:border-scan-500 focus:outline-none focus:ring-2 focus:ring-scan-500/30"
            />
            <button
              onClick={usarCodigo} disabled={ocupado || codigoDigitado.length < 4}
              className="mt-4 w-full rounded-xl bg-scan-500 py-3 text-sm font-semibold text-visao-950 transition hover:bg-scan-400 disabled:opacity-40"
            >
              Entrar na minha compra
            </button>
          </section>
        )}

        {cesta && (
          <>
            <section className="mt-5 flex items-center justify-between rounded-2xl border border-visao-700 bg-visao-900/80 px-4 py-3">
              <div>
                <p className="text-[11px] uppercase tracking-wide text-visao-100/50">Sua compra</p>
                <p className="font-mono text-sm tracking-widest">{cesta.codigo}</p>
              </div>
              <StatusPill status={cesta.status} />
            </section>

            {cesta.status === 'PAGA' ? (
              <Recibo cesta={cesta} onNova={novaCompra} />
            ) : cesta.status === 'CANCELADA' ? (
              <section className="mt-6 rounded-3xl border border-visao-700 bg-visao-900/80 p-6 text-center">
                <p className="text-3xl">👋</p>
                <p className="mt-2 font-display text-lg font-semibold">Compra cancelada</p>
                <p className="mt-1 text-sm text-visao-100/70">Tudo que estava na cesta voltou para a prateleira.</p>
                <button onClick={novaCompra} className="mt-5 w-full rounded-xl border border-visao-600 py-3 text-sm font-medium hover:bg-visao-800">Começar outra compra</button>
              </section>
            ) : (
              <>
                <section className="mt-4" aria-live="polite">
                  <div className="flex items-center gap-2">
                    <span className="relative flex h-2.5 w-2.5"><span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-scan-400 opacity-75" /><span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-scan-500" /></span>
                    <p className="text-xs text-visao-100/60">As câmeras estão acompanhando. Pegue o que quiser.</p>
                  </div>

                  {cesta.itens.length === 0 ? (
                    <div className="mt-4 rounded-3xl border border-dashed border-visao-600 px-6 py-12 text-center">
                      <p className="text-4xl">🧺</p>
                      <p className="mt-3 font-display text-base font-semibold">Cesta vazia</p>
                      <p className="mt-1 text-sm text-visao-100/60">Quando você pegar um produto, ele aparece aqui sozinho.</p>
                    </div>
                  ) : (
                    <ul className="mt-4 space-y-2">
                      {cesta.itens.map((item) => (
                        <li
                          key={item.produto_id}
                          className={`flex items-center justify-between rounded-2xl border px-4 py-3 transition-colors duration-700 ${novoItem === item.produto_id ? 'border-scan-500 bg-scan-500/15' : 'border-visao-700 bg-visao-900/80'}`}
                        >
                          <div className="min-w-0">
                            <p className="truncate text-sm font-medium">{item.nome}</p>
                            <p className="text-xs text-visao-100/60">{item.quantidade} × {moeda(item.preco)}</p>
                          </div>
                          <p className="font-mono text-sm">{moeda(item.subtotal)}</p>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>

                {cesta.eventos_recentes.length > 0 && (
                  <section className="mt-5">
                    <p className="text-[11px] uppercase tracking-wide text-visao-100/50">O que a câmera viu</p>
                    <ul className="mt-2 space-y-1">
                      {cesta.eventos_recentes.slice(0, 4).map((e, i) => (
                        <li key={`${e.data_hora}-${i}`} className="flex justify-between text-xs text-visao-100/70">
                          <span>{e.tipo === 'RETIRADA' ? '➕ Você pegou' : '↩️ Você devolveu'} {e.quantidade}× {e.produto_nome}</span>
                          <span className="font-mono text-visao-100/40">{hora(e.data_hora)}</span>
                        </li>
                      ))}
                    </ul>
                  </section>
                )}

                <div className="mt-auto pt-6">
                  <div className="mb-3 flex items-end justify-between">
                    <p className="text-sm text-visao-100/60">{cesta.total_unidades} {cesta.total_unidades === 1 ? 'item' : 'itens'}</p>
                    <p className="font-display text-3xl font-semibold">{moeda(cesta.total)}</p>
                  </div>
                  <button
                    onClick={() => executar(() => pagarCesta(cesta.codigo))} disabled={ocupado || cesta.total_unidades === 0}
                    className="w-full rounded-2xl bg-scan-500 py-4 text-base font-semibold text-visao-950 transition hover:bg-scan-400 disabled:opacity-40"
                  >
                    Pagar {moeda(cesta.total)}
                  </button>
                  <button
                    onClick={() => { if (window.confirm('Sair sem comprar? Tudo volta para a prateleira.')) void executar(() => sairSemComprar(cesta.codigo)) }}
                    disabled={ocupado}
                    className="mt-2 w-full rounded-2xl py-3 text-sm text-visao-100/60 hover:text-white"
                  >
                    Sair sem comprar
                  </button>
                  <p className="mt-3 text-center text-[11px] text-visao-100/40">Pagamento simulado (protótipo). Nenhuma cobrança real é feita.</p>
                </div>
              </>
            )}
          </>
        )}
      </div>
    </div>
  )
}

function StatusPill({ status }: { status: CestaCliente['status'] }) {
  const mapa = {
    EM_ANDAMENTO: ['Comprando', 'bg-scan-500/15 text-scan-400'],
    PAGA: ['Paga', 'bg-emerald-500/15 text-emerald-300'],
    CANCELADA: ['Cancelada', 'bg-visao-700 text-visao-100/70'],
  } as const
  const [texto, classe] = mapa[status]
  return <span className={`rounded-full px-3 py-1 text-xs font-medium ${classe}`}>{texto}</span>
}

function Recibo({ cesta, onNova }: { cesta: CestaCliente; onNova: () => void }) {
  return (
    <section className="mt-6 rounded-3xl border border-emerald-400/30 bg-visao-900/80 p-6">
      <p className="text-center text-4xl">✅</p>
      <h1 className="mt-2 text-center font-display text-xl font-semibold">Compra concluída!</h1>
      <p className="mt-1 text-center text-sm text-visao-100/60">Obrigado e volte sempre. Pode sair da loja.</p>
      <ul className="mt-5 space-y-1.5 border-t border-visao-700 pt-4 text-sm">
        {cesta.itens.map((i) => (
          <li key={i.produto_id} className="flex justify-between"><span>{i.quantidade}× {i.nome}</span><span className="font-mono">{moeda(i.subtotal)}</span></li>
        ))}
      </ul>
      <p className="mt-4 flex justify-between border-t border-visao-700 pt-4 font-display text-lg font-semibold"><span>Total</span><span>{moeda(cesta.total)}</span></p>
      {cesta.pago_em && <p className="mt-1 text-right text-[11px] text-visao-100/40">{hora(cesta.pago_em)} · pagamento simulado</p>}
      <button onClick={onNova} className="mt-5 w-full rounded-xl border border-visao-600 py-3 text-sm font-medium hover:bg-visao-800">Nova compra</button>
    </section>
  )
}
