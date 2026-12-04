import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Campo from '../components/Campo'
import VentanaCambiarContrasena from '../components/perfil/VentanaCambiarContrasena'
import { useAvisos } from '../hooks/useAvisos'
import { mensajeDeError } from '../services/api'
import { obtenerMisParcelas } from '../services/parcelas'
import { actualizarPerfil, obtenerPerfil, validarPerfil } from '../services/perfil'
import { cerrarSesion, iniciales, obtenerUsuario } from '../services/sesion'
import { fechaLarga } from '../utils/fechas'
// El botón de regresar usa .detalle-regresar de Detalle de parcela.
import './DetalleParcela.css'
import './Perfil.css'

const ROLES = { productor: 'Productor', administrador: 'Administrador' }
const ESTATUS = { activo: 'Activo', inactivo: 'Inactivo' }

function formularioDe(perfil) {
  return { nombre: perfil?.nombre ?? '', correo: perfil?.correo ?? '', telefono: perfil?.telefono ?? '' }
}

// Campos que cambiaron respecto a lo guardado, ya sin espacios de más.
function cambiosDe(formulario, perfil) {
  const original = formularioDe(perfil)
  return Object.fromEntries(
    Object.entries(formulario)
      .map(([campo, valor]) => [campo, valor.trim()])
      .filter(([campo, valor]) => valor !== (original[campo] ?? '').trim()),
  )
}

export default function Perfil() {
  const navigate = useNavigate()
  const { mostrar } = useAvisos()
  const usuario = obtenerUsuario()
  const idProductor = usuario?.id_productor ?? null
  const esProductor = idProductor !== null

  const [perfil, setPerfil] = useState(null)
  const [resumen, setResumen] = useState(null)
  const [fallo, setFallo] = useState(false)
  const [formulario, setFormulario] = useState(formularioDe(usuario))
  const [errores, setErrores] = useState({})
  const [guardando, setGuardando] = useState(false)
  const [cambiandoContrasena, setCambiandoContrasena] = useState(false)

  // El administrador no tiene datos de productor: solo se muestran los de su cuenta.
  useEffect(() => {
    if (!esProductor) return
    let vigente = true
    obtenerPerfil(idProductor)
      .then((datos) => {
        if (!vigente) return
        setPerfil(datos)
        setFormulario(formularioDe(datos))
      })
      .catch((error) => {
        console.error(error)
        if (vigente) setFallo(true)
      })
    obtenerMisParcelas(idProductor)
      .then((datos) => vigente && setResumen(datos.resumen))
      .catch((error) => console.error(error))
    return () => {
      vigente = false
    }
  }, [esProductor, idProductor])

  const nombre = perfil?.nombre ?? usuario?.nombre ?? 'Usuario'
  const cambios = perfil ? cambiosDe(formulario, perfil) : {}
  const hayCambios = Object.keys(cambios).length > 0

  function cambiar(campo, valor) {
    setFormulario((f) => ({ ...f, [campo]: valor }))
    setErrores((e) => ({ ...e, [campo]: undefined }))
  }

  async function guardar(evento) {
    evento.preventDefault()
    if (!hayCambios || guardando) return
    const encontrados = validarPerfil(formulario)
    if (Object.keys(encontrados).length > 0) {
      setErrores(encontrados)
      return
    }
    setGuardando(true)
    try {
      const actualizado = await actualizarPerfil(idProductor, cambios)
      setPerfil((p) => ({ ...p, ...actualizado }))
      setFormulario(formularioDe(actualizado))
      mostrar({ tipo: 'exito', titulo: 'Cambios guardados', mensaje: 'Tus datos se actualizaron.' })
    } catch (error) {
      console.error(error)
      mostrar({ tipo: 'error', titulo: 'No se pudo guardar', mensaje: mensajeDeError(error) })
    } finally {
      setGuardando(false)
    }
  }

  function salir() {
    cerrarSesion()
    navigate('/login')
  }

  const estatus = perfil?.estatus ?? 'activo'
  const dato = (valor) => (resumen ? valor : '—')

  return (
    <>
      <div className="pagina-encabezado perfil-encabezado">
        <div className="detalle-titulo">
          <button type="button" className="detalle-regresar" aria-label="Regresar" onClick={() => navigate(-1)}>
            <i className="bi bi-arrow-left" />
          </button>
          <div>
            <h1>Mi perfil</h1>
            <p className="perfil-subtitulo">Tus datos de productor y de acceso a INAGRI</p>
          </div>
        </div>
      </div>

      {fallo && (
        <div className="perfil-aviso" role="alert">
          <i className="bi bi-exclamation-circle" aria-hidden="true" />
          No se pudieron cargar tus datos. Intenta de nuevo en un momento.
        </div>
      )}

      <div className="perfil">
        <section className="panel perfil-tarjeta" aria-label="Resumen de la cuenta">
          <span className="perfil-avatar" aria-hidden="true">
            {iniciales(nombre)}
          </span>
          <h2>{nombre}</h2>
          <div className="perfil-etiquetas">
            <span className="perfil-etiqueta">{ROLES[usuario?.rol] ?? 'Usuario'}</span>
            <span className={`perfil-etiqueta ${estatus === 'activo' ? '' : 'perfil-etiqueta-gris'}`}>
              <span className={`punto ${estatus === 'activo' ? 'punto-verde' : 'punto-gris'}`} />
              {ESTATUS[estatus] ?? estatus}
            </span>
          </div>

          <hr />
          <dl className="perfil-cuenta">
            <div>
              <dt>Comunidad</dt>
              <dd>{perfil?.comunidad || '—'}</dd>
            </div>
            <div>
              <dt>Miembro desde</dt>
              <dd>{fechaLarga(perfil?.fecha_alta)}</dd>
            </div>
          </dl>

          {esProductor && (
            <>
              <hr />
              <dl className="perfil-resumen">
                <div>
                  <dt>Parcelas</dt>
                  <dd>{dato(resumen?.parcelas)}</dd>
                </div>
                <div>
                  <dt>Sensores</dt>
                  <dd>{dato(resumen?.sensores_total)}</dd>
                </div>
                <div>
                  <dt>Atención</dt>
                  <dd className={resumen?.parcelas_con_alerta > 0 ? 'perfil-atencion' : ''}>
                    {dato(resumen?.parcelas_con_alerta)}
                  </dd>
                </div>
              </dl>
            </>
          )}
        </section>

        <div className="perfil-columna">
          <form className="panel perfil-datos" onSubmit={guardar} noValidate aria-labelledby="titulo-datos">
            <header>
              <h2 id="titulo-datos">Datos personales</h2>
              <p>
                {esProductor
                  ? 'Así te identifica tu cooperativa en INAGRI'
                  : 'La cuenta de administrador no tiene datos de productor que editar aquí.'}
              </p>
            </header>

            <fieldset disabled={!esProductor || !perfil || guardando}>
              <div className="perfil-fila">
                <Campo etiqueta="Nombre completo" error={errores.nombre}>
                  <input
                    value={formulario.nombre}
                    onChange={(e) => cambiar('nombre', e.target.value)}
                    autoComplete="name"
                    maxLength={100}
                  />
                </Campo>
                <Campo etiqueta="Correo electrónico" error={errores.correo} ayuda="Con él inicias sesión">
                  <input
                    type="email"
                    value={formulario.correo}
                    onChange={(e) => cambiar('correo', e.target.value)}
                    autoComplete="email"
                    maxLength={100}
                  />
                </Campo>
              </div>
              <div className="perfil-fila">
                <Campo etiqueta="Teléfono (opcional)" error={errores.telefono}>
                  <input
                    type="tel"
                    value={formulario.telefono}
                    onChange={(e) => cambiar('telefono', e.target.value)}
                    autoComplete="tel"
                    maxLength={20}
                    placeholder="777 123 4567"
                  />
                </Campo>
                <Campo etiqueta="Rol" ayuda="Lo asigna el administrador">
                  <span className="perfil-rol">
                    {ROLES[usuario?.rol] ?? '—'}
                    <i className="bi bi-lock" aria-hidden="true" />
                  </span>
                </Campo>
              </div>
            </fieldset>

            {esProductor && (
              <div className="ventana-pie">
                <button
                  type="button"
                  className="boton boton-secundario"
                  disabled={!hayCambios || guardando}
                  onClick={() => {
                    setFormulario(formularioDe(perfil))
                    setErrores({})
                  }}
                >
                  Cancelar
                </button>
                <button type="submit" className="boton boton-primario" disabled={!hayCambios || guardando}>
                  <i className="bi bi-check-lg" aria-hidden="true" />
                  {guardando ? 'Guardando…' : 'Guardar cambios'}
                </button>
              </div>
            )}
          </form>

          <section className="panel perfil-fila-accion" aria-labelledby="titulo-contrasena">
            <div className="perfil-accion-texto">
              <span className="perfil-accion-icono" aria-hidden="true">
                <i className="bi bi-key" />
              </span>
              <div>
                <h2 id="titulo-contrasena">Contraseña</h2>
                <p>Cámbiala si crees que alguien más la conoce</p>
              </div>
            </div>
            <button type="button" className="boton perfil-boton-contorno" onClick={() => setCambiandoContrasena(true)}>
              Cambiar contraseña
            </button>
          </section>

          <section className="panel perfil-fila-accion" aria-labelledby="titulo-sesion">
            <div>
              <h2 id="titulo-sesion">Sesión</h2>
              <p>Saldrás de INAGRI en este dispositivo</p>
            </div>
            <button type="button" className="boton perfil-boton-salir" onClick={salir}>
              <i className="bi bi-box-arrow-right" aria-hidden="true" />
              Cerrar sesión
            </button>
          </section>
        </div>
      </div>

      {cambiandoContrasena && <VentanaCambiarContrasena alCerrar={() => setCambiandoContrasena(false)} />}
    </>
  )
}
