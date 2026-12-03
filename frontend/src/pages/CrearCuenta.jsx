import { useState } from 'react'
import logo from '../assets/logo-inagri.png'
import AvisoError from '../components/login/AvisoError'
import CampoLogin from '../components/login/CampoLogin'
import {
  IconoCandado,
  IconoCorreo,
  IconoFlecha,
  IconoPersona,
  IconoTelefono,
  IconoUbicacion,
  IconoVolver,
} from '../components/login/Iconos'
import ReglasContrasena from '../components/login/ReglasContrasena'
import { crearCuenta, reglasContrasena } from '../services/sesion'

// Vista "Crear cuenta" dentro de la pantalla de acceso (misma tarjeta de vidrio que el login).
// Crea una cuenta de productor con POST /auth/registro y, si sale bien, entra de inmediato.
function CrearCuenta({ onVolver, alEntrar }) {
  const [datos, setDatos] = useState({
    nombre: '',
    correo: '',
    telefono: '',
    comunidad: '',
    contrasena: '',
    confirmacion: '',
  })
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')

  const reglas = reglasContrasena(datos.contrasena, datos.confirmacion)
  const contrasenaValida = reglas.every((regla) => regla.cumple)

  const cambiar = (campo) => (e) => setDatos({ ...datos, [campo]: e.target.value })

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!contrasenaValida || enviando) return
    setEnviando(true)
    setError('')
    try {
      const usuario = await crearCuenta({
        nombre: datos.nombre.trim(),
        correo: datos.correo.trim(),
        telefono: datos.telefono.trim(),
        comunidad: datos.comunidad.trim(),
        contrasena: datos.contrasena,
      })
      alEntrar(usuario)
    } catch (err) {
      setError(err.message)
      setEnviando(false)
    }
  }

  return (
    <form className="login-card registro" onSubmit={handleSubmit}>
      <img src={logo} alt="INAGRI Monitoreo Agrícola" className="login-logo" />

      <h1>Crea tu cuenta</h1>
      <p className="subtitulo">Registra tus datos para monitorear tus parcelas.</p>

      <AvisoError mensaje={error} />

      <CampoLogin
        etiqueta="Nombre completo"
        icono={<IconoPersona />}
        placeholder="Ej. Ana Vega Ramírez"
        autoComplete="name"
        maxLength={100}
        value={datos.nombre}
        onChange={cambiar('nombre')}
        required
      />

      <CampoLogin
        etiqueta="Correo"
        icono={<IconoCorreo />}
        tipo="email"
        placeholder="correo@ejemplo.com"
        autoComplete="email"
        maxLength={100}
        value={datos.correo}
        onChange={cambiar('correo')}
        required
      />

      <div className="fila-campos">
        <div>
          <CampoLogin
            etiqueta="Teléfono"
            opcional
            icono={<IconoTelefono />}
            tipo="tel"
            placeholder="777 123 4567"
            autoComplete="tel"
            pattern="[0-9+\- ]{7,20}"
            title="De 7 a 20 caracteres: números, espacios, + o -"
            value={datos.telefono}
            onChange={cambiar('telefono')}
          />
        </div>
        <div>
          <CampoLogin
            etiqueta="Comunidad"
            opcional
            icono={<IconoUbicacion />}
            placeholder="Ej. Cuautla"
            maxLength={100}
            value={datos.comunidad}
            onChange={cambiar('comunidad')}
          />
        </div>
      </div>

      <CampoLogin
        etiqueta="Contraseña"
        icono={<IconoCandado />}
        tipo="password"
        placeholder="••••••••"
        autoComplete="new-password"
        maxLength={72}
        value={datos.contrasena}
        onChange={cambiar('contrasena')}
        required
      />

      <CampoLogin
        etiqueta="Confirmar contraseña"
        icono={<IconoCandado />}
        tipo="password"
        placeholder="••••••••"
        autoComplete="new-password"
        maxLength={72}
        value={datos.confirmacion}
        onChange={cambiar('confirmacion')}
        required
      />

      <ReglasContrasena contrasena={datos.contrasena} confirmacion={datos.confirmacion} />

      <button type="submit" className="btn-login" disabled={!contrasenaValida || enviando}>
        {enviando ? 'Creando cuenta…' : <>Crear cuenta <IconoFlecha /></>}
      </button>

      <button type="button" className="volver" onClick={onVolver}>
        <IconoVolver /> Ya tengo cuenta, iniciar sesión
      </button>
    </form>
  )
}

export default CrearCuenta
