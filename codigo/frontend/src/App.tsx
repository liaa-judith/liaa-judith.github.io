import { type FormEvent, useEffect, useState } from 'react'
import { ApiError, eu, limparSessao, login as loginApi, obterToken, registrarEmpresa } from './api'
import { ClienteLoja } from './components/ClienteLoja'
import { DemoLoja } from './components/DemoLoja'
import { Painel } from './components/Painel'
import type { Usuario } from './types'

// Tela do cliente: endereco /#/cliente (ou /#/cliente?loja=1). Nao usa login.
export default function App() {
  const hash = window.location.hash
  if (hash.startsWith('#/demo')) return <DemoLoja />
  return hash.startsWith('#/cliente') ? <ClienteLoja /> : <AppPainel />
}

function AppPainel() {
  const [usuario, setUsuario] = useState<Usuario | null>(null)
  const [carregando, setCarregando] = useState(true)

  useEffect(() => {
    if (!obterToken()) {
      setCarregando(false)
      return
    }
    eu()
      .then(setUsuario)
      .catch(() => limparSessao())
      .finally(() => setCarregando(false))
  }, [])

  if (carregando) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-visao-950 text-visao-100">
        <p className="font-mono text-sm">Carregando…</p>
      </div>
    )
  }

  if (!usuario) {
    return <TelaEntrada onEntrar={setUsuario} />
  }

  return <Painel usuario={usuario} onSair={() => { limparSessao(); setUsuario(null) }} />
}

const campo = 'w-full rounded-xl border border-visao-600 bg-visao-950/60 px-3.5 py-2.5 text-sm text-white placeholder:text-visao-100/30 focus:border-scan-500 focus:outline-none focus:ring-2 focus:ring-scan-500/30'
const rotulo = 'mb-1 block text-[11px] font-medium uppercase tracking-wide text-visao-100/50'

function TelaEntrada({ onEntrar }: { onEntrar: (u: Usuario) => void }) {
  const [modo, setModo] = useState<'login' | 'cadastro'>('login')

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-visao-950 px-4">
      <div className="pointer-events-none absolute inset-0 opacity-40" style={{
        backgroundImage: 'radial-gradient(circle at 1px 1px, rgba(34,211,238,0.15) 1px, transparent 0)',
        backgroundSize: '28px 28px',
      }} />
      <div className="relative w-full max-w-sm rounded-3xl border border-visao-700 bg-visao-900/80 p-8 shadow-2xl shadow-black/40 backdrop-blur">
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-scan-500/15 text-lg">🛒</span>
          <div>
            <p className="font-display text-lg font-semibold text-white">SmartStock Vision</p>
            <p className="text-[11px] uppercase tracking-[0.14em] text-visao-100/50">Inventário inteligente</p>
          </div>
        </div>

        {modo === 'login' ? <FormLogin onEntrar={onEntrar} /> : <FormCadastro onEntrar={onEntrar} />}

        <p className="mt-5 text-center text-[11px] text-visao-100/40">
          {modo === 'login' ? (
            <>Sua empresa ainda não tem conta?{' '}
              <button onClick={() => setModo('cadastro')} className="font-medium text-scan-400 hover:underline">Criar conta</button>
            </>
          ) : (
            <>Já tem conta?{' '}
              <button onClick={() => setModo('login')} className="font-medium text-scan-400 hover:underline">Entrar</button>
            </>
          )}
        </p>
      </div>
    </div>
  )
}

function FormLogin({ onEntrar }: { onEntrar: (u: Usuario) => void }) {
  const [email, setEmail] = useState('proprietario@demo.smartstockvision.com')
  const [senha, setSenha] = useState('demo1234')
  const [erro, setErro] = useState('')
  const [enviando, setEnviando] = useState(false)

  async function entrar(e: FormEvent) {
    e.preventDefault()
    setEnviando(true)
    setErro('')
    try {
      await loginApi(email, senha)
      onEntrar(await eu())
    } catch (err) {
      setErro(err instanceof ApiError ? err.message : 'Não foi possível entrar agora.')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <form onSubmit={entrar} className="mt-7 flex flex-col gap-3">
      <div>
        <label className={rotulo}>E-mail</label>
        <input value={email} onChange={(e) => setEmail(e.target.value)} className={campo} />
      </div>
      <div>
        <label className={rotulo}>Senha</label>
        <input type="password" value={senha} onChange={(e) => setSenha(e.target.value)} className={campo} />
      </div>
      {erro && <p className="text-xs text-red-400">{erro}</p>}
      <button
        type="submit"
        disabled={enviando}
        className="mt-2 rounded-xl bg-scan-500 py-2.5 text-sm font-semibold text-visao-950 transition hover:bg-scan-400 disabled:opacity-60"
      >
        {enviando ? 'Entrando…' : 'Entrar'}
      </button>
    </form>
  )
}

function FormCadastro({ onEntrar }: { onEntrar: (u: Usuario) => void }) {
  const [nomeEmpresa, setNomeEmpresa] = useState('')
  const [nomeUsuario, setNomeUsuario] = useState('')
  const [email, setEmail] = useState('')
  const [senha, setSenha] = useState('')
  const [erro, setErro] = useState('')
  const [enviando, setEnviando] = useState(false)

  async function cadastrar(e: FormEvent) {
    e.preventDefault()
    if (senha.length < 6) {
      setErro('A senha precisa ter pelo menos 6 caracteres.')
      return
    }
    setEnviando(true)
    setErro('')
    try {
      await registrarEmpresa(nomeEmpresa, nomeUsuario, email, senha)
      onEntrar(await eu())
    } catch (err) {
      setErro(err instanceof ApiError ? err.message : 'Não foi possível criar a conta agora.')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <form onSubmit={cadastrar} className="mt-7 flex flex-col gap-3">
      <div>
        <label className={rotulo}>Nome da empresa</label>
        <input value={nomeEmpresa} onChange={(e) => setNomeEmpresa(e.target.value)} required className={campo} placeholder="Ex: Mercadinho da Esquina" />
      </div>
      <div>
        <label className={rotulo}>Seu nome</label>
        <input value={nomeUsuario} onChange={(e) => setNomeUsuario(e.target.value)} required className={campo} />
      </div>
      <div>
        <label className={rotulo}>E-mail</label>
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required className={campo} />
      </div>
      <div>
        <label className={rotulo}>Senha</label>
        <input type="password" value={senha} onChange={(e) => setSenha(e.target.value)} required className={campo} placeholder="Mínimo 6 caracteres" />
      </div>
      {erro && <p className="text-xs text-red-400">{erro}</p>}
      <button
        type="submit"
        disabled={enviando}
        className="mt-2 rounded-xl bg-scan-500 py-2.5 text-sm font-semibold text-visao-950 transition hover:bg-scan-400 disabled:opacity-60"
      >
        {enviando ? 'Criando conta…' : 'Criar conta'}
      </button>
    </form>
  )
}
