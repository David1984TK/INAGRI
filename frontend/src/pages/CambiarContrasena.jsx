import { useState } from 'react'
import logo from '../assets/logo-inagri.png'
import AvisoError from '../components/login/AvisoError'
import CampoLogin from '../components/login/CampoLogin'
import { IconoCandado, IconoFlecha, IconoVolver } from '../components/login/Iconos'
import ReglasContrasena from '../components/login/ReglasContrasena'
import { cambiarContrasena, reglasContrasena } from '../services/sesion'

// Vista para quien entra con la contraseña temporal que le dio el administrador.
// El back no deja usar nada más hasta cambiarla (PUT /auth/contrasena).
// contrasenaActual es la que acaba de escribir en el login, para no pedírsela otra vez.
function CambiarContrasena({ contrasenaActual, onVolver, alEntrar }) {
  const [nueva, setNueva] = useState('')
  const [confirmacion, setConfirmacion] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')

  const reglas = reglasContrasena(nueva, confirmacion)
  const valida = reglas.every((regla) => regla.cumple)

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!valida || enviando) return
    setEnviando(true)
    setError('')
    try {
      alEntrar(await cambiarContrasena(contrasenaActual, nueva))
    } catch (err) {
      setError(err.message)
      setEnviando(false)
    }
  }

  return (
    <form className="login-card" onSubmit={handleSubmit}>
      <img src={logo} alt="INAGRI Monitoreo Agrícola" className="login-logo" />

      <h1>Crea tu contraseña</h1>
      <p className="subtitulo">
        Entraste con una contraseña temporal. Elige una nueva para continuar.
      </p>

      <AvisoError mensaje={error} />

      <CampoLogin
        etiqueta="Contraseña nueva"
        icono={<IconoCandado />}
        tipo="password"
        placeholder="••••••••"
        autoComplete="new-password"
        maxLength={72}
        value={nueva}
        onChange={(e) => setNueva(e.target.value)}
        required
      />

      <CampoLogin
        etiqueta="Confirmar contraseña"
        icono={<IconoCandado />}
        tipo="password"
        placeholder="••••••••"
        autoComplete="new-password"
        maxLength={72}
        value={confirmacion}
        onChange={(e) => setConfirmacion(e.target.value)}
        required
      />

      <ReglasContrasena contrasena={nueva} confirmacion={confirmacion} />

      <button type="submit" className="btn-login" disabled={!valida || enviando}>
        {enviando ? 'Guardando…' : <>Guardar y entrar <IconoFlecha /></>}
      </button>

      <button type="button" className="volver" onClick={onVolver}>
        <IconoVolver /> Volver a iniciar sesión
      </button>
    </form>
  )
}

export default CambiarContrasena
