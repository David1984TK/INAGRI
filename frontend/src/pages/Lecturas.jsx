import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import GraficaDoble from '../components/GraficaDoble'
import VentanaAgregarDatos from '../components/parcelas/VentanaAgregarDatos'
import SinDatos from '../components/SinDatos'
import { mensajeDeError } from '../services/api'
import { obtenerDetalleParcela, obtenerLecturasSensor, obtenerParcelas } from '../services/parcelas'
import { aISOUtc, fechaHoraLectura, fechaISO, fechaLarga, inicioDelDia, sumarDias } from '../utils/fechas'
import { redondear } from '../utils/parcelas'
// La tabla y los segmentos usan las clases de Detalle de parcela (.tabla, .segmentos).
import './DetalleParcela.css'
import './Lecturas.css'

const POR_PAGINA = 5
const PAGINAS_VISIBLES = 5
const DIAS_MAXIMOS = 31
const MS_HORA = 3600000

// Rangos rápidos. Las horas son las que acepta el back (de 1 a 168).
const RANGOS = [
  { clave: '1h', etiqueta: '1 h', horas: 1 },
  { clave: '24h', etiqueta: '24 h', horas: 24 },
  { clave: '7d', etiqueta: '7 d', horas: 168 },
]

function nombreSensor(sensor) {
  return sensor?.descripcion ?? (sensor ? `Sensor ${sensor.id_sensor}` : '—')
}

function claseEstado(sensor) {
  if (!sensor) return 'punto-gris'
  if (sensor.estado === 'en_linea') return 'punto-verde'
  if (sensor.estado === 'inactivo') return 'punto-gris'
  return 'punto-naranja'
}

// Ventana de tiempo que se consulta: un rango rápido (últimas N horas) o de un día a otro.
function ventanaDe(filtro) {
  const ahora = new Date()
  const rapido = RANGOS.find((r) => r.clave === filtro.rango)
  if (rapido) {
    return { desde: new Date(ahora.getTime() - rapido.horas * MS_HORA), hasta: ahora, consulta: { horas: rapido.horas } }
  }
  const desde = inicioDelDia(filtro.desde)
  const finDelDia = inicioDelDia(sumarDias(filtro.hasta, 1))
  const hasta = finDelDia > ahora ? ahora : finDelDia
  return { desde, hasta, consulta: { desde: aISOUtc(desde), hasta: aISOUtc(hasta) } }
}

function problemaDeFechas(filtro) {
  if (filtro.rango !== 'personalizado') return ''
  if (!filtro.desde || !filtro.hasta) return 'Elige las dos fechas.'
  if (filtro.desde > filtro.hasta) return 'La fecha "Desde" debe ser anterior o igual a "Hasta".'
  if (inicioDelDia(filtro.desde) > new Date()) return 'La fecha "Desde" no puede ser futura.'
  const dias = (inicioDelDia(filtro.hasta) - inicioDelDia(filtro.desde)) / (24 * MS_HORA) + 1
  if (dias > DIAS_MAXIMOS) return `El rango no puede ser mayor a ${DIAS_MAXIMOS} días.`
  return ''
}

// Cinco etiquetas para el eje X. Si el rango termina ahora y dura dos días o menos,
// se dice "Hace N h"; si no, se muestran las fechas.
function etiquetasEje(desde, hasta) {
  const total = hasta - desde
  const terminaAhora = Date.now() - hasta < 5 * 60000
  return [0, 1, 2, 3, 4].map((i) => {
    const t = desde.getTime() + (total * i) / 4
    const faltan = hasta - t
    if (terminaAhora && total <= 48 * MS_HORA) {
      if (i === 4) return 'Ahora'
      if (total <= 2 * MS_HORA) return `Hace ${Math.round(faltan / 60000)} min`
      return `Hace ${Math.round(faltan / MS_HORA)} h`
    }
    const fecha = new Date(t)
    if (total <= 48 * MS_HORA) {
      return fecha.toLocaleString('es-MX', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }).replace('.', '')
    }
    return fecha.toLocaleDateString('es-MX', { day: 'numeric', month: 'short' }).replace('.', '')
  })
}

// Números de página alrededor de la actual (como máximo PAGINAS_VISIBLES).
function paginasVisibles(actual, total) {
  const inicio = Math.max(1, Math.min(actual - Math.floor(PAGINAS_VISIBLES / 2), total - PAGINAS_VISIBLES + 1))
  return Array.from({ length: Math.min(PAGINAS_VISIBLES, total) }, (_, i) => inicio + i)
}

export default function Lecturas() {
  const [parametros, setParametros] = useSearchParams()
  const idParcelaUrl = Number(parametros.get('parcela')) || null
  const idSensorUrl = Number(parametros.get('sensor')) || null

  const [parcelas, setParcelas] = useState(null)
  const [detalle, setDetalle] = useState(null)
  const [filtro, setFiltro] = useState(() => {
    const hoy = fechaISO(new Date())
    return { rango: '24h', desde: sumarDias(hoy, -1), hasta: hoy }
  })
  const [consulta, setConsulta] = useState({ clave: null, lecturas: [], ventana: null, error: '' })
  const [pagina, setPagina] = useState(1)
  const [recarga, setRecarga] = useState(0)
  const [agregando, setAgregando] = useState(false)

  // Parcelas del usuario (el administrador ve todas).
  useEffect(() => {
    let vigente = true
    obtenerParcelas()
      .then((lista) => vigente && setParcelas(lista))
      .catch((error) => {
        console.error(error)
        if (vigente) setParcelas([])
      })
    return () => {
      vigente = false
    }
  }, [])

  const listaParcelas = parcelas ?? []
  const parcela = listaParcelas.find((p) => p.id_parcela === idParcelaUrl) ?? listaParcelas[0] ?? null
  const idParcela = parcela?.id_parcela ?? null

  // Sensores de la parcela elegida.
  useEffect(() => {
    if (idParcela === null) return
    let vigente = true
    obtenerDetalleParcela(idParcela)
      .then((respuesta) => vigente && setDetalle(respuesta))
      .catch((error) => {
        console.error(error)
        if (vigente) setDetalle({ parcela: { id_parcela: idParcela }, sensores: [] })
      })
    return () => {
      vigente = false
    }
  }, [idParcela, recarga])

  const sensores = detalle?.parcela?.id_parcela === idParcela ? detalle.sensores : []
  const sensor = sensores.find((s) => s.id_sensor === idSensorUrl) ?? sensores[0] ?? null
  const idSensor = sensor?.id_sensor ?? null
  const problema = problemaDeFechas(filtro)

  // Lecturas del sensor en el rango elegido. Cada consulta guarda su clave: mientras la
  // clave guardada no sea la actual, se está cargando.
  const clave = `${idSensor}|${filtro.rango}|${filtro.desde}|${filtro.hasta}|${recarga}`
  useEffect(() => {
    if (idSensor === null || problema) return
    let vigente = true
    const ventana = ventanaDe(filtro)
    obtenerLecturasSensor(idSensor, ventana.consulta)
      .then((respuesta) => {
        if (!vigente) return
        setConsulta({ clave, lecturas: respuesta.lecturas, ventana, error: '' })
        setPagina(1)
      })
      .catch((error) => {
        console.error(error)
        if (vigente) {
          setConsulta({ clave, lecturas: [], ventana, error: mensajeDeError(error, 'No se pudieron cargar las lecturas.') })
        }
      })
    return () => {
      vigente = false
    }
  }, [idSensor, filtro, problema, clave])

  // Mientras se elige parcela o sensor, las lecturas anteriores no se muestran.
  const cargando = idSensor !== null && !problema && consulta.clave !== clave
  const lecturas = idSensor === null || problema || cargando ? [] : consulta.lecturas
  const totalPaginas = Math.max(1, Math.ceil(lecturas.length / POR_PAGINA))
  const paginaActual = Math.min(pagina, totalPaginas)
  const visibles = lecturas.slice((paginaActual - 1) * POR_PAGINA, paginaActual * POR_PAGINA)
  const ventana = (!cargando && consulta.ventana) || ventanaDe(filtro)
  const etiquetas = useMemo(() => etiquetasEje(ventana.desde, ventana.hasta), [ventana])

  // Fechas que se muestran en los filtros: las del rango rápido o las que eligió el usuario.
  const fechasMostradas =
    filtro.rango === 'personalizado'
      ? { desde: filtro.desde, hasta: filtro.hasta }
      : { desde: fechaISO(ventana.desde), hasta: fechaISO(ventana.hasta) }

  function elegirParcela(id) {
    setParametros({ parcela: String(id) }, { replace: true })
  }

  function elegirSensor(id) {
    setParametros({ parcela: String(idParcela), sensor: String(id) }, { replace: true })
  }

  function cambiarFecha(campo, valor) {
    setFiltro({ ...fechasMostradas, [campo]: valor, rango: 'personalizado' })
  }

  const sensoresParaAgregar = sensores
    .filter((s) => s.estatus !== 'inactivo')
    .map((s) => ({ ...s, id_parcela: idParcela, parcela: parcela?.nombre }))

  const textoTotal =
    cargando
      ? 'Cargando…'
      : `${lecturas.length} ${lecturas.length === 1 ? 'lectura' : 'lecturas'} en el rango`

  let mensajeVacio = 'No hay lecturas de este sensor en el rango elegido.'
  if (parcelas !== null && listaParcelas.length === 0) mensajeVacio = 'Aún no tienes parcelas registradas.'
  else if (detalle && sensores.length === 0) mensajeVacio = 'Esta parcela no tiene sensores asignados.'
  else if (problema) mensajeVacio = problema
  else if (consulta.error) mensajeVacio = consulta.error

  return (
    <>
      <div className="pagina-encabezado lecturas-encabezado">
        <div>
          <h1>Lecturas</h1>
          <p className="pagina-subtitulo">Historial de lecturas de tus sensores</p>
        </div>
        <button type="button" className="boton boton-primario" onClick={() => setAgregando(true)} disabled={sensoresParaAgregar.length === 0}>
          <i className="bi bi-plus-lg" aria-hidden="true" />
          Agregar datos
        </button>
      </div>

      <section className="panel lecturas-filtros" aria-label="Filtros">
        <label className="filtro">
          <i className="bi bi-geo-alt filtro-icono" aria-hidden="true" />
          <span className="sr-only">Parcela</span>
          <select value={idParcela ?? ''} onChange={(e) => elegirParcela(Number(e.target.value))} disabled={listaParcelas.length === 0}>
            {listaParcelas.length === 0 && <option value="">{parcelas === null ? 'Cargando…' : 'Sin parcelas'}</option>}
            {listaParcelas.map((p) => (
              <option key={p.id_parcela} value={p.id_parcela}>
                {p.nombre}
              </option>
            ))}
          </select>
        </label>

        <label className="filtro">
          <span className={`punto ${claseEstado(sensor)}`} aria-hidden="true" />
          <span className="sr-only">Sensor</span>
          <select value={idSensor ?? ''} onChange={(e) => elegirSensor(Number(e.target.value))} disabled={sensores.length === 0}>
            {sensores.length === 0 && <option value="">Sin sensores</option>}
            {sensores.map((s) => (
              <option key={s.id_sensor} value={s.id_sensor}>
                {nombreSensor(s)}
              </option>
            ))}
          </select>
        </label>

        <span className="lecturas-separador" aria-hidden="true" />

        <label className="filtro filtro-fecha">
          <span className="filtro-etiqueta">Desde</span>
          <i className="bi bi-calendar3 filtro-icono" aria-hidden="true" />
          <input
            type="date"
            value={fechasMostradas.desde}
            max={fechaISO(new Date())}
            onChange={(e) => cambiarFecha('desde', e.target.value)}
            aria-label={`Desde, ${fechaLarga(fechasMostradas.desde)}`}
          />
        </label>
        <i className="bi bi-arrow-right lecturas-flecha" aria-hidden="true" />
        <label className="filtro filtro-fecha">
          <span className="filtro-etiqueta">Hasta</span>
          <i className="bi bi-calendar3 filtro-icono" aria-hidden="true" />
          <input
            type="date"
            value={fechasMostradas.hasta}
            max={fechaISO(new Date())}
            onChange={(e) => cambiarFecha('hasta', e.target.value)}
            aria-label={`Hasta, ${fechaLarga(fechasMostradas.hasta)}`}
          />
        </label>

        <div className="segmentos lecturas-rangos" role="group" aria-label="Rango rápido">
          {RANGOS.map((r) => (
            <button
              key={r.clave}
              type="button"
              className={`segmento ${filtro.rango === r.clave ? 'activo' : ''}`}
              aria-pressed={filtro.rango === r.clave}
              onClick={() => setFiltro((f) => ({ ...f, rango: r.clave }))}
            >
              {r.etiqueta}
            </button>
          ))}
        </div>
      </section>

      {problema && (
        <p className="lecturas-problema" role="alert">
          <i className="bi bi-exclamation-circle" aria-hidden="true" /> {problema}
        </p>
      )}

      <section className="panel lecturas-panel" aria-labelledby="titulo-evolucion">
        <header className="lecturas-panel-encabezado">
          <div className="lecturas-panel-titulo">
            <h2 id="titulo-evolucion">Evolución · {nombreSensor(sensor)}</h2>
            <span>{textoTotal}</span>
          </div>
          <div className="lecturas-leyenda" aria-hidden="true">
            <span>
              <i className="lecturas-leyenda-punto lecturas-leyenda-humedad" /> Humedad (%)
            </span>
            <span>
              <i className="lecturas-leyenda-punto lecturas-leyenda-temperatura" /> Temperatura (°C)
            </span>
          </div>
        </header>
        {lecturas.length > 0 ? (
          <GraficaDoble lecturas={lecturas} desde={ventana.desde.getTime()} hasta={ventana.hasta.getTime()} etiquetasX={etiquetas} />
        ) : (
          <SinDatos className="lecturas-grafica-vacia" texto={cargando ? 'Cargando lecturas…' : mensajeVacio} />
        )}
      </section>

      <section className="panel lecturas-panel lecturas-tabla" aria-labelledby="titulo-tabla">
        <header className="lecturas-panel-encabezado">
          <h2 id="titulo-tabla">Lecturas del sensor {nombreSensor(sensor)}</h2>
          <span className="lecturas-nota">Las lecturas no se pueden modificar</span>
        </header>
        <div className="tabla-envoltura">
          <table className="tabla">
            <thead>
              <tr>
                <th scope="col">Fecha y hora</th>
                <th scope="col">Sensor</th>
                <th scope="col">Humedad</th>
                <th scope="col">Temperatura</th>
              </tr>
            </thead>
            <tbody>
              {visibles.length > 0 ? (
                visibles.map((l) => (
                  <tr key={l.fecha_hora}>
                    <td>
                      <strong>{fechaHoraLectura(l.fecha_hora)}</strong>
                    </td>
                    <td>{nombreSensor(sensor)}</td>
                    <td>{redondear(l.humedad)} %</td>
                    <td>{redondear(l.temperatura)} °C</td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={4} className="tabla-vacia">
                    Sin datos que mostrar
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        {lecturas.length > 0 && (
          <footer className="paginacion">
            <span>
              Mostrando {(paginaActual - 1) * POR_PAGINA + 1}–{Math.min(paginaActual * POR_PAGINA, lecturas.length)} de{' '}
              {lecturas.length} lecturas
            </span>
            <nav className="paginacion-paginas" aria-label="Páginas">
              <button
                type="button"
                className="pagina"
                aria-label="Página anterior"
                disabled={paginaActual === 1}
                onClick={() => setPagina(paginaActual - 1)}
              >
                <i className="bi bi-chevron-left" />
              </button>
              {paginasVisibles(paginaActual, totalPaginas).map((n) => (
                <button
                  key={n}
                  type="button"
                  className={`pagina ${n === paginaActual ? 'activa' : ''}`}
                  aria-current={n === paginaActual ? 'page' : undefined}
                  onClick={() => setPagina(n)}
                >
                  {n}
                </button>
              ))}
              <button
                type="button"
                className="pagina"
                aria-label="Página siguiente"
                disabled={paginaActual === totalPaginas}
                onClick={() => setPagina(paginaActual + 1)}
              >
                <i className="bi bi-chevron-right" />
              </button>
            </nav>
          </footer>
        )}
      </section>

      {agregando && (
        <VentanaAgregarDatos
          sensores={sensoresParaAgregar}
          idSensorInicial={idSensor}
          alCerrar={() => setAgregando(false)}
          alGuardar={() => {
            setAgregando(false)
            setRecarga((n) => n + 1)
          }}
        />
      )}
    </>
  )
}
