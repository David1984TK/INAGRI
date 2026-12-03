import { useId, useState } from 'react'
import { IconoOjo } from './Iconos'

// Campo de las vistas de acceso: etiqueta, caja blanca redondeada con ícono a la izquierda
// y, para contraseñas, el botón del ojo para mostrarla u ocultarla.
// Usa las clases .campo y .campo-icono de IniciarSesion.css.
export default function CampoLogin({ etiqueta, opcional = false, icono, tipo = 'text', ...entrada }) {
  const id = useId()
  const [verTexto, setVerTexto] = useState(false)
  const esContrasena = tipo === 'password'

  return (
    <>
      <label htmlFor={id}>
        {etiqueta}
        {opcional && <span className="opcional"> (opcional)</span>}
      </label>
      <div className="campo">
        <span className="campo-icono">{icono}</span>
        <input id={id} type={esContrasena && verTexto ? 'text' : tipo} {...entrada} />
        {esContrasena && (
          <button
            type="button"
            className="ojo"
            onClick={() => setVerTexto(!verTexto)}
            aria-label={verTexto ? 'Ocultar contraseña' : 'Mostrar contraseña'}
          >
            <IconoOjo oculto={!verTexto} />
          </button>
        )}
      </div>
    </>
  )
}
