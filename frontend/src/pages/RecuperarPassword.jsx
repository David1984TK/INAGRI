import { useState } from 'react'
import logo from '../assets/logo-inagri.png'
import { IconoCorreo, IconoFlecha, IconoVolver } from '../components/login/Iconos'

const IconoCheck = () => (
  <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
    <path d="m5 12.5 4.5 4.5L19 7.5" />
  </svg>
)

function RecuperarPassword({ onVolver }) {
  const [correo, setCorreo] = useState('')
  const [enviado, setEnviado] = useState(false)

  const handleSubmit = (e) => {
    e.preventDefault()
    // Aquí conectarás con tu backend, por ejemplo:
    // fetch('http://localhost:8000/recuperar-password', {
    //   method: 'POST',
    //   headers: { 'Content-Type': 'application/json' },
    //   body: JSON.stringify({ correo }),
    // })
    console.log('Recuperar contraseña para:', correo)
    setEnviado(true)
  }

  return (
    <form className="login-card" onSubmit={handleSubmit}>
      <img src={logo} alt="INAGRI Monitoreo Agrícola" className="login-logo" />

      {!enviado ? (
        <>
          <h1>¿Olvidaste tu contraseña?</h1>
          <p className="subtitulo">
            Escribe tu correo y te enviaremos un enlace para crear una nueva.
          </p>

          <label htmlFor="correo-recuperar">Correo</label>
          <div className="campo">
            <span className="campo-icono"><IconoCorreo /></span>
            <input
              id="correo-recuperar"
              type="email"
              placeholder="correo@ejemplo.com"
              value={correo}
              onChange={(e) => setCorreo(e.target.value)}
              required
            />
          </div>

          <button type="submit" className="btn-login">
            Enviar enlace <IconoFlecha />
          </button>
        </>
      ) : (
        <div className="exito">
          <span className="exito-icono"><IconoCheck /></span>
          <h1>Revisa tu correo</h1>
          <p className="subtitulo">
            Si <strong>{correo}</strong> está registrado, recibirás un enlace
            para restablecer tu contraseña en unos minutos.
          </p>
          <button
            type="button"
            className="reenviar"
            onClick={() => setEnviado(false)}
          >
            ¿No te llegó? Intentar de nuevo
          </button>
        </div>
      )}

      <button type="button" className="volver" onClick={onVolver}>
        <IconoVolver /> Volver a iniciar sesión
      </button>
    </form>
  )
}

export default RecuperarPassword