import { useEffect, useState } from 'react'
import type { ChangeEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Camera, Mail, Upload, User } from 'lucide-react'
import { apiChamada, ApiErro } from '../api/cliente'
import type { RespostaMe, RespostaPerfil } from '../api/tipos'
import { Botao } from '../components/Botao'
import { Campo } from '../components/Campo'
import { CampoTexto } from '../components/CampoTexto'
import { Navbar } from '../components/Navbar'
import estilos from './Perfil.module.css'

const LIMITE_BIO = 500

const LIMITE_BIO_ALERTA = 450

const MIMES_FOTO_PERMITIDOS = ['image/jpeg', 'image/png', 'image/webp']

const TAMANHO_MAX_FOTO = 2 * 1024 * 1024

const MSG_GUARDA_UPLOAD = 'Selecione um arquivo JPEG, PNG ou WebP de até 2MB.'

export default function Perfil() {
  const navegar = useNavigate()
  const queryCliente = useQueryClient()

  const consultaPerfil = useQuery({
    queryKey: ['perfil'],
    queryFn: () => apiChamada<RespostaPerfil>('/api/perfil', { semRedirect: true }),
  })

  const consultaMe = useQuery({
    queryKey: ['me'],
    queryFn: () => apiChamada<RespostaMe>('/api/auth/me', { semRedirect: true }),
  })

  const perfil = consultaPerfil.data?.perfil

  const [arquivoFoto, setArquivoFoto] = useState<File | null>(null)
  const [previewFoto, setPreviewFoto] = useState<string | null>(null)
  const [versaoFoto, setVersaoFoto] = useState<number | null>(null)
  const [erroFoto, setErroFoto] = useState<string | null>(null)
  const [statusFoto, setStatusFoto] = useState<string | null>(null)

  const enviarFoto = useMutation({
    mutationFn: (arquivo: File) => {
      const form = new FormData()
      form.append('foto', arquivo)
      return apiChamada<{ sucesso: boolean; url_foto: string }>('/api/perfil/foto', {
        metodo: 'POST',
        formulario: form,
      })
    },
    onSuccess: () => {
      setVersaoFoto(Date.now())

      if (previewFoto) URL.revokeObjectURL(previewFoto)
      setArquivoFoto(null)
      setPreviewFoto(null)
      setErroFoto(null)
      setStatusFoto('Foto atualizada.')
      void queryCliente.invalidateQueries({ queryKey: ['me'] })
      void queryCliente.invalidateQueries({ queryKey: ['perfil'] })
    },
    onError: (erro) => {
      setStatusFoto(null)
      setErroFoto(
        erro instanceof ApiErro ? erro.erro : 'Erro de conexão. Tente novamente.',
      )
    },
  })

  function aoSelecionarArquivo(evento: ChangeEvent<HTMLInputElement>) {
    const arquivo = evento.target.files?.[0] ?? null

    evento.target.value = ''
    setStatusFoto(null)
    setErroFoto(null)
    if (!arquivo) return

    if (!MIMES_FOTO_PERMITIDOS.includes(arquivo.type) || arquivo.size > TAMANHO_MAX_FOTO) {
      setArquivoFoto(null)
      setPreviewFoto(null)
      setErroFoto(MSG_GUARDA_UPLOAD)
      return
    }
    setArquivoFoto(arquivo)
    setPreviewFoto(URL.createObjectURL(arquivo))
  }

  function aoDescartarSelecao() {
    if (previewFoto) URL.revokeObjectURL(previewFoto)
    setArquivoFoto(null)
    setPreviewFoto(null)
    setErroFoto(null)
    setStatusFoto(null)
  }

  useEffect(() => {
    return () => {
      if (previewFoto) URL.revokeObjectURL(previewFoto)
    }
  }, [previewFoto])

  function aoSalvarFoto() {
    if (!arquivoFoto) return
    setErroFoto(null)
    enviarFoto.mutate(arquivoFoto)
  }

  const [nome, setNome] = useState('')
  const [bio, setBio] = useState('')
  const [nomeSalvo, setNomeSalvo] = useState('')
  const [bioSalvo, setBioSalvo] = useState('')
  const [erroNome, setErroNome] = useState<string | null>(null)
  const [erroBio, setErroBio] = useState<string | null>(null)
  const [statusForm, setStatusForm] = useState<string | null>(null)
  const [falhaForm, setFalhaForm] = useState<string | null>(null)
  const [formHidratado, setFormHidratado] = useState(false)

  useEffect(() => {
    if (!perfil || formHidratado) return
    setNome(perfil.nome)
    setBio(perfil.bio ?? '')
    setNomeSalvo(perfil.nome)
    setBioSalvo(perfil.bio ?? '')
    setFormHidratado(true)
  }, [perfil, formHidratado])

  const salvarPerfil = useMutation({
    mutationFn: (dados: { nome: string; bio: string }) =>
      apiChamada('/api/perfil', { metodo: 'PUT', corpo: dados }),
    onSuccess: (_resposta, dados) => {
      setNomeSalvo(dados.nome)
      setBioSalvo(dados.bio)
      setErroNome(null)
      setErroBio(null)
      setFalhaForm(null)
      setStatusForm('Alterações salvas.')

      void queryCliente.invalidateQueries({ queryKey: ['me'] })
      void queryCliente.invalidateQueries({ queryKey: ['perfil'] })
    },
    onError: (erro) => {
      setStatusForm(null)
      if (erro instanceof ApiErro && erro.codigo === 'VALIDACAO') {
        for (const parte of erro.erro.split('; ')) {
          if (parte.startsWith('A bio')) setErroBio(parte)
          else setErroNome(parte)
        }
        return
      }
      setFalhaForm(
        erro instanceof ApiErro ? erro.erro : 'Erro de conexão. Tente novamente.',
      )
    },
  })

  function aoEditarNome(valor: string) {
    setNome(valor)
    setStatusForm(null)
    setErroNome(null)
  }

  function aoEditarBio(valor: string) {
    setBio(valor)
    setStatusForm(null)
    setErroBio(null)
  }

  function aoDescartarAlteracoes() {
    setNome(nomeSalvo)
    setBio(bioSalvo)
    setErroNome(null)
    setErroBio(null)
    setStatusForm(null)
    setFalhaForm(null)
  }

  function aoSalvarAlteracoes() {
    setFalhaForm(null)
    salvarPerfil.mutate({ nome, bio })
  }

  useEffect(() => {
    if (consultaPerfil.error instanceof ApiErro && consultaPerfil.error.status === 401) {
      navegar('/login', { replace: true })
    }
  }, [consultaPerfil.error, navegar])

  if (consultaPerfil.isPending) {
    return <p className={estilos.centro}>Carregando…</p>
  }

  const erro = consultaPerfil.error
  if (erro instanceof ApiErro && erro.status === 401) {
    return <p className={estilos.centro}>Redirecionando para o login…</p>
  }

  if (erro || !perfil) {
    return (
      <div className={estilos.pagina}>
        <Navbar />
        <main className={estilos.conteudo}>
          <div className={estilos.painelErro} role="alert">
            <p className={estilos.painelErroTexto}>
              {erro instanceof ApiErro ? erro.erro : 'Erro de conexão. Tente novamente.'}
            </p>
            <div className={estilos.acoes}>
              <Botao variante="primario" onClick={() => void consultaPerfil.refetch()}>
                Tentar novamente
              </Botao>
              <Botao variante="secundario" onClick={() => navegar('/')}>
                Voltar ao Dashboard
              </Botao>
            </div>
          </div>
        </main>
      </div>
    )
  }

  const contadorPerigo = bio.length > LIMITE_BIO_ALERTA

  const fotoAtual = perfil.foto_perfil_url
    ? versaoFoto !== null
      ? `${perfil.foto_perfil_url}?v=${versaoFoto}`
      : perfil.foto_perfil_url
    : null
  const avatarVisivel = previewFoto ?? fotoAtual

  return (
    <div className={estilos.pagina}>
      <Navbar />
      <main className={estilos.conteudo}>
        <h1 className={estilos.titulo}>Meu Perfil</h1>

        <section className={estilos.cartao} aria-label="Foto de perfil">
          <h2 className={estilos.cartaoTitulo}>
            <Camera size={18} aria-hidden="true" />
            Foto de perfil
          </h2>
          <div className={estilos.identidade}>
            <label className={estilos.avatarEnvoltorio}>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className={estilos.entradaArquivo}
                onChange={aoSelecionarArquivo}
                disabled={enviarFoto.isPending}
              />
              {avatarVisivel ? (
                <img src={avatarVisivel} alt="" className={estilos.avatar} />
              ) : (
                <span className={estilos.avatar} aria-hidden="true">
                  {perfil.nome.charAt(0).toUpperCase()}
                </span>
              )}
              <span className={estilos.overlay}>
                <Upload size={18} aria-hidden="true" />
                Alterar foto
              </span>
            </label>
            <div className={estilos.dados}>
              <p className={estilos.nome}>{perfil.nome}</p>
              <p className={estilos.bio}>{perfil.bio || 'Nenhuma bio definida.'}</p>
              <ul className={estilos.dicas}>
                <li>Formatos: JPEG, PNG ou WebP</li>
                <li>Tamanho máximo: 2MB</li>
                <li>A foto será recortada em proporção 1:1</li>
              </ul>
              {erroFoto ? (
                <p className={estilos.falha} role="alert">
                  {erroFoto}
                </p>
              ) : null}
              {statusFoto ? (
                <p className={estilos.status} role="status">
                  {statusFoto}
                </p>
              ) : null}
              {arquivoFoto ? (
                <div className={estilos.acoes}>
                  <Botao
                    variante="primario"
                    carregando={enviarFoto.isPending}
                    onClick={aoSalvarFoto}
                  >
                    {enviarFoto.isPending ? 'Enviando...' : 'Salvar foto'}
                  </Botao>
                  <Botao
                    variante="secundario"
                    disabled={enviarFoto.isPending}
                    onClick={aoDescartarSelecao}
                  >
                    Descartar seleção
                  </Botao>
                </div>
              ) : null}
            </div>
          </div>
        </section>

        <section className={estilos.cartao} aria-label="Informações pessoais">
          <h2 className={estilos.cartaoTitulo}>
            <User size={18} aria-hidden="true" />
            Informações pessoais
          </h2>

          <div>
            <Campo
              rotulo="Nome de exibição"
              placeholder="Seu nome completo"
              value={nome}
              onChange={(evento) => aoEditarNome(evento.target.value)}
              erro={erroNome}
              autoComplete="name"
            />
            {!erroNome ? (
              <p className={estilos.dica}>Entre 2 e 100 caracteres</p>
            ) : null}
          </div>

          <div>
            <CampoTexto
              rotulo="Bio"
              placeholder="Conte um pouco sobre você, seus interesses e o que está estudando..."
              hint="Opcional — máximo 500 caracteres"
              value={bio}
              onChange={(evento) => aoEditarBio(evento.target.value)}
              erro={erroBio}
            />
            <p
              className={
                contadorPerigo
                  ? `${estilos.contador} ${estilos.contadorPerigo}`
                  : estilos.contador
              }
            >
              {bio.length}/{LIMITE_BIO}
            </p>
          </div>

          {falhaForm ? (
            <p className={estilos.falha} role="alert">
              {falhaForm}
            </p>
          ) : null}
          {statusForm ? (
            <p className={estilos.status} role="status">
              {statusForm}
            </p>
          ) : null}

          <div className={estilos.acoes}>
            <Botao
              variante="primario"
              carregando={salvarPerfil.isPending}
              onClick={aoSalvarAlteracoes}
            >
              {salvarPerfil.isPending ? 'Salvando...' : 'Salvar alterações'}
            </Botao>
            <Botao
              variante="secundario"
              disabled={salvarPerfil.isPending}
              onClick={aoDescartarAlteracoes}
            >
              Descartar alterações
            </Botao>
          </div>
        </section>

        <section className={estilos.cartao} aria-label="Conta">
          <h2 className={estilos.cartaoTitulo}>
            <Mail size={18} aria-hidden="true" />
            Conta
          </h2>
          <div className={estilos.contaLinhas}>
            <div className={estilos.contaLinha}>
              <span className={estilos.contaRotulo}>E-mail</span>
              <span className={estilos.contaValor}>
                {consultaMe.data?.usuario?.email ?? '—'}
              </span>
            </div>
            <div className={estilos.contaLinha}>
              <span className={estilos.contaRotulo}>Tipo de conta</span>
              <span className={estilos.badge}>Membro</span>
            </div>
          </div>
          <p className={estilos.nota}>
            Para alterar o e-mail ou a senha, use a{' '}
            <Link to="/recuperar-senha" className={estilos.notaLink}>
              recuperação de senha
            </Link>
            .
          </p>
        </section>
      </main>
    </div>
  )
}
