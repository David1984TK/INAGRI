import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import logo from '../assets/logo-inagri.png'
import AvisoError from '../components/login/AvisoError'
import CampoLogin from '../components/login/CampoLogin'
import { IconoCandado, IconoCorreo, IconoFlecha } from '../components/login/Iconos'
import { iniciarSesion, sesionCompleta } from '../services/sesion'
import CambiarContrasena from './CambiarContrasena'
import CrearCuenta from './CrearCuenta'
import './IniciarSesion.css'
import RecuperarPassword from './RecuperarPassword'

/* ---------- Iconos de las tarjetas decorativas ---------- */
const IconoGota = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11Z" />
  </svg>
)

const IconoTermometro = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M14 14.5V5a2 2 0 0 0-4 0v9.5a4 4 0 1 0 4 0Z" />
  </svg>
)

const IconoCheck = () => (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M20 12a8 8 0 1 1-4.5-7.2" />
    <path d="m8.5 12 2.5 2.5L20 6" />
  </svg>
)

/* ---------- Mini gráfica ---------- */
const Grafica = ({ puntos }) => {
  const linea = `M${puntos.join(' L')}`
  const area = `${linea} L${puntos[puntos.length - 1].split(',')[0]},50 L0,50 Z`
  const [ux, uy] = puntos[puntos.length - 1].split(',')
  return (
    <svg className="grafica" viewBox="0 0 190 50" preserveAspectRatio="none">
      <path d={area} fill="rgba(22,128,60,0.15)" />
      <path d={linea} fill="none" stroke="#16803c" strokeWidth="2" strokeLinejoin="round" />
      <circle cx={ux} cy={uy} r="3.5" fill="#16803c" />
    </svg>
  )
}

/* ---------- Componente principal ---------- */
function IniciarSesion() {
  const navigate = useNavigate()
  const [correo, setCorreo] = useState('')
  const [password, setPassword] = useState('')
  // 'login' | 'recuperar' | 'registro' | 'cambiar' (contraseña temporal)
  const [vista, setVista] = useState('login')
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')

  // Con sesión ya iniciada no tiene caso mostrar el login.
  if (vista === 'login' && sesionCompleta()) {
    return <Navigate to="/parcelas" replace />
  }

  const entrar = () => {
    window.scrollTo(0, 0)
    navigate('/parcelas', { replace: true })
  }

  const irA = (nueva) => {
    setError('')
    setVista(nueva)
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (enviando) return
    setEnviando(true)
    setError('')
    try {
      const usuario = await iniciarSesion(correo.trim(), password)
      if (usuario.debe_cambiar_contrasena) {
        setVista('cambiar')
      } else {
        entrar()
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setEnviando(false)
    }
  }

  return (
    <main className="login-page">
      {/* Tarjetas decorativas */}
      <div className="widget widget-humedad">
        <div className="widget-cabecera">
          <span className="widget-icono"><IconoGota /></span>
          <span>Humedad</span>
        </div>
        <p className="widget-valor">42<small>%</small></p>
        <Grafica puntos={['0,40','20,28','45,26','70,27','90,32','110,18','140,16','165,17','188,22']} />
      </div>

      <div className="widget widget-temperatura">
        <div className="widget-cabecera">
          <span className="widget-icono"><IconoTermometro /></span>
          <span>Temperatura</span>
        </div>
        <p className="widget-valor">27<small> °C</small></p>
        <Grafica puntos={['0,36','20,30','50,32','80,30','100,22','130,22','160,24','188,18']} />
      </div>

      <div className="widget widget-sensores">
        <div className="sensores-fila">
          <span>Sensores en línea</span>
          <strong>9 de 10</strong>
        </div>
        <div className="barras">
          {Array.from({ length: 10 }).map((_, i) => (
            <span key={i} className={i < 9 ? 'activa' : ''} />
          ))}
        </div>
      </div>

      <div className="widget widget-parcela">
        <span className="parcela-check"><IconoCheck /></span>
        <div>
          <strong>Parcela Norte</strong>
          <p>Óptima · hace 2 min</p>
        </div>
      </div>

      {vista === 'recuperar' && <RecuperarPassword onVolver={() => irA('login')} />}

      {vista === 'registro' && <CrearCuenta onVolver={() => irA('login')} alEntrar={entrar} />}

      {vista === 'cambiar' && (
        <CambiarContrasena contrasenaActual={password} onVolver={() => irA('login')} alEntrar={entrar} />
      )}

      {vista === 'login' && (
        <form className="login-card" onSubmit={handleSubmit}>
          <img src={logo} alt="INAGRI Monitoreo Agrícola" className="login-logo" />

          <h1>Bienvenido</h1>
          <p className="subtitulo">Entra a tu cuenta de INAGRI.</p>

          <AvisoError mensaje={error} />

          <CampoLogin
            etiqueta="Correo"
            icono={<IconoCorreo />}
            tipo="email"
            placeholder="correo@ejemplo.com"
            autoComplete="email"
            value={correo}
            onChange={(e) => setCorreo(e.target.value)}
            required
          />

          <CampoLogin
            etiqueta="Contraseña"
            icono={<IconoCandado />}
            tipo="password"
            placeholder="••••••••"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />

          <button type="button" className="olvido" onClick={() => irA('recuperar')}>
            ¿Olvidaste tu contraseña?
          </button>

          <button type="submit" className="btn-login" disabled={enviando}>
            {enviando ? 'Entrando…' : <>Iniciar sesión <IconoFlecha /></>}
          </button>

          <p className="pie-registro">
            ¿No tienes cuenta?{' '}
            <button type="button" className="enlace" onClick={() => irA('registro')}>
              Crear cuenta
            </button>
          </p>
        </form>
      )}
    </main>
  )
}

export default IniciarSesion