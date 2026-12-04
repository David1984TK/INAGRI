import { useState } from 'react'
import { useAvisos } from '../../hooks/useAvisos'
import { ErrorApi, mensajeDeError } from '../../services/api'
import { cambiarContrasena, reglasContrasena } from '../../services/sesion'
import Campo from '../Campo'
import Ventana from '../Ventana'
import './VentanaCambiarContrasena.css'

const ERROR_ACTUAL = 'La contraseña actual no es correcta.'

// Campo de contraseña con candado a la izquierda y botón para mostrarla u ocultarla.
function CampoContrasena({ etiqueta, error, valor, alCambiar, autoComplete, autoFocus }) {
  const [visible, setVisible] = useState(false)
  return (
    <Campo
      etiqueta={etiqueta}
      icono="bi-lock"
      error={
        error && (
          <>
            <i className="bi bi-exclamation-circle" aria-hidden="true" /> {error}
          </>
        )
      }
    >
      <input
        type={visible ? 'text' : 'password'}
        value={valor}
        onChange={(e) => alCambiar(e.target.value)}
        placeholder="••••••••"
        autoComplete={autoComplete}
        maxLength={72}
        aria-invalid={Boolean(error)}
        data-autofocus={autoFocus || undefined}
      />
      <button
        type="button"
        className="campo-ojo"
        aria-label={visible ? 'Ocultar contraseña' : 'Mostrar contraseña'}
        onClick={() => setVisible((v) => !v)}
      >
        <i className={`bi ${visible ? 'bi-eye' : 'bi-eye-slash'}`} aria-hidden="true" />
      </button>
    </Campo>
  )
}

// Ventana "Cambiar contraseña" de Mi perfil (04b). Si la contraseña actual no es correcta,
// lo marca debajo de ese campo (04c); al guardar, avisa con una notificación (04d).
export default function VentanaCambiarContrasena({ alCerrar }) {
  const { mostrar } = useAvisos()
  const [campos, setCampos] = useState({ actual: '', nueva: '', confirmacion: '' })
  const [errores, setErrores] = useState({})
  const [guardando, setGuardando] = useState(false)

  const reglas = reglasContrasena(campos.nueva, campos.confirmacion)
  const valida = Boolean(campos.actual) && reglas.every((r) => r.cumple)

  function cambiar(campo, valor) {
    setCampos((c) => ({ ...c, [campo]: valor }))
    setErrores((e) => ({ ...e, [campo]: undefined }))
  }

  async function guardar(evento) {
    evento.preventDefault()
    if (!valida || guardando) return
    setGuardando(true)
    try {
      await cambiarContrasena(campos.actual, campos.nueva)
      mostrar({ tipo: 'exito', titulo: 'Contraseña actualizada', mensaje: 'Se guardó correctamente.' })
      alCerrar()
    } catch (error) {
      setGuardando(false)
      // 400: problema con lo que escribió; se muestra junto al campo que corresponde.
      if (error instanceof ErrorApi && error.estado === 400) {
        setErrores(error.message === ERROR_ACTUAL ? { actual: error.message } : { nueva: error.message })
        return
      }
      console.error(error)
      mostrar({ tipo: 'error', titulo: 'No se pudo guardar', mensaje: mensajeDeError(error) })
    }
  }

  return (
    <Ventana
      titulo="Cambiar contraseña"
      subtitulo="Elige una contraseña nueva y segura"
      icono="bi-key"
      ancho={520}
      alCerrar={alCerrar}
    >
      <form className="ventana-cuerpo" onSubmit={guardar} noValidate>
        <CampoContrasena
          etiqueta="Contraseña actual"
          valor={campos.actual}
          alCambiar={(v) => cambiar('actual', v)}
          error={errores.actual}
          autoComplete="current-password"
          autoFocus
        />
        <CampoContrasena
          etiqueta="Nueva contraseña"
          valor={campos.nueva}
          alCambiar={(v) => cambiar('nueva', v)}
          error={errores.nueva}
          autoComplete="new-password"
        />
        <CampoContrasena
          etiqueta="Confirmar nueva contraseña"
          valor={campos.confirmacion}
          alCambiar={(v) => cambiar('confirmacion', v)}
          autoComplete="new-password"
        />

        <ul className="requisitos" aria-label="Requisitos de la contraseña">
          {reglas.map((regla) => (
            <li key={regla.texto} className={regla.cumple ? 'cumple' : ''}>
              <span className="requisito-marca" aria-hidden="true">
                <i className="bi bi-check" />
              </span>
              {regla.texto}
              <span className="sr-only">{regla.cumple ? ' (cumple)' : ' (pendiente)'}</span>
            </li>
          ))}
        </ul>

        <div className="ventana-pie">
          <button type="button" className="boton boton-secundario" onClick={alCerrar}>
            Cancelar
          </button>
          <button type="submit" className="boton boton-primario" disabled={!valida || guardando}>
            <i className="bi bi-check-lg" aria-hidden="true" />
            {guardando ? 'Guardando…' : 'Actualizar contraseña'}
          </button>
        </div>
      </form>
    </Ventana>
  )
}
