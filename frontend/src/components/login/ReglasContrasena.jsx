import { reglasContrasena } from '../../services/sesion'
import { IconoPalomita } from './Iconos'

// Lista de requisitos de la contraseña que se van marcando en verde mientras se escribe.
export default function ReglasContrasena({ contrasena, confirmacion }) {
  return (
    <ul className="reglas" aria-label="Requisitos de la contraseña">
      {reglasContrasena(contrasena, confirmacion).map((regla) => (
        <li key={regla.texto} className={regla.cumple ? 'cumple' : ''}>
          <span className="regla-marca"><IconoPalomita /></span>
          {regla.texto}
        </li>
      ))}
    </ul>
  )
}
