import logo from '../assets/logo-inagri.png'
import { IconoVolver } from '../components/login/Iconos'

// Ícono de persona con candado: el acceso lo recupera el administrador.
const IconoAdministrador = () => (
  <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="10" cy="8" r="4" />
    <path d="M3 20a7 7 0 0 1 10.5-6" />
    <rect x="15" y="15" width="6" height="5" rx="1" />
    <path d="M16.5 15v-1.5a1.5 1.5 0 0 1 3 0V15" />
  </svg>
)

// "¿Olvidaste tu contraseña?" No hay recuperación por correo: el administrador de la
// cooperativa le asigna una contraseña temporal, que la app obliga a cambiar al entrar.
function RecuperarPassword({ onVolver }) {
  return (
    <div className="login-card">
      <img src={logo} alt="INAGRI Monitoreo Agrícola" className="login-logo" />

      <div className="exito">
        <span className="exito-icono"><IconoAdministrador /></span>
        <h1>¿Olvidaste tu contraseña?</h1>
        <p className="subtitulo">
          Para recuperar tu acceso, contacta al <strong>administrador de tu cooperativa</strong>.
          Te dará una contraseña temporal que cambiarás al entrar.
        </p>
      </div>

      <button type="button" className="volver" onClick={onVolver}>
        <IconoVolver /> Volver a iniciar sesión
      </button>
    </div>
  )
}

export default RecuperarPassword
