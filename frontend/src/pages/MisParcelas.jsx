import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import FranjaResumen from '../components/parcelas/FranjaResumen'
import TarjetaParcela, { TarjetaVacia } from '../components/parcelas/TarjetaParcela'
import VentanaAgregarDatos from '../components/parcelas/VentanaAgregarDatos'
import VentanaEliminarParcela from '../components/parcelas/VentanaEliminarParcela'
import VentanaParcela from '../components/parcelas/VentanaParcela'
import { obtenerMisParcelas, obtenerProductores, obtenerSensoresProductor } from '../services/parcelas'
import { obtenerUsuario } from '../services/sesion'
import './MisParcelas.css'

const TARJETAS_VACIAS = 3

export default function MisParcelas() {
  const usuario = obtenerUsuario()
  // El administrador no tiene parcelas propias: elige de qué productor verlas. La elección
  // va en la URL (?productor=3) para que se conserve al volver del detalle de una parcela.
  const esAdmin = usuario?.rol === 'administrador'
  const [parametros, setParametros] = useSearchParams()
  const [productores, setProductores] = useState(null)
  const elegido = Number(parametros.get('productor')) || null
  const idProductor = esAdmin
    ? (elegido ?? productores?.find((p) => p.estatus === 'activo')?.id_productor ?? productores?.[0]?.id_productor ?? null)
    : (usuario?.id_productor ?? null)
  const [datos, setDatos] = useState(null)
  const [fallo, setFallo] = useState(false)
  const [recarga, setRecarga] = useState(0)
  const [ventana, setVentana] = useState(null)
  const [sensores, setSensores] = useState(null)

  useEffect(() => {
    if (!esAdmin) return
    let vigente = true
    obtenerProductores()
      .then((lista) => vigente && setProductores(lista))
      .catch((error) => {
        console.error(error)
        if (vigente) {
          setProductores([])
          setFallo(true)
        }
      })
    return () => {
      vigente = false
    }
  }, [esAdmin])

  useEffect(() => {
    // Mientras el administrador no tenga la lista de productores, no hay a quién consultar.
    if (esAdmin && !idProductor) return
    let vigente = true
    obtenerMisParcelas(idProductor)
      .then((respuesta) => {
        if (!vigente) return
        setDatos(respuesta)
        setFallo(false)
      })
      .catch((error) => {
        console.error(error)
        if (vigente) setFallo(true)
      })
    return () => {
      vigente = false
    }
  }, [esAdmin, idProductor, recarga])

  function elegirProductor(valor) {
    setDatos(null)
    setParametros(valor ? { productor: valor } : {}, { replace: true })
  }

  const parcelas = datos?.parcelas ?? []
  const cerrar = () => setVentana(null)
  const recargar = () => {
    setVentana(null)
    setRecarga((n) => n + 1)
  }

  function abrirAgregarDatos() {
    setSensores(null)
    setVentana({ tipo: 'agregar' })
    obtenerSensoresProductor(idProductor)
      .then(setSensores)
      .catch((error) => {
        console.error(error)
        setSensores([])
      })
  }

  return (
    <>
      <div className="pagina-encabezado">
        <h1>{esAdmin ? 'Parcelas' : 'Mis parcelas'}</h1>
        {esAdmin && (
          <label className="selector-productor">
            <i className="bi bi-person" aria-hidden="true" />
            <span className="sr-only">Productor</span>
            <select
              value={idProductor ?? ''}
              onChange={(e) => elegirProductor(e.target.value)}
              disabled={!productores?.length}
            >
              {productores === null && <option value="">Cargando…</option>}
              {productores?.length === 0 && <option value="">Sin productores</option>}
              {productores?.map((p) => (
                <option key={p.id_productor} value={p.id_productor}>
                  {p.nombre}
                  {p.estatus === 'activo' ? '' : ' (inactivo)'}
                </option>
              ))}
            </select>
          </label>
        )}
        <button
          type="button"
          className="boton boton-primario"
          disabled={!idProductor}
          onClick={() => setVentana({ tipo: 'nueva' })}
        >
          <i className="bi bi-plus-lg" aria-hidden="true" />
          Nueva parcela
        </button>
      </div>

      <FranjaResumen resumen={datos?.resumen} parcelas={parcelas} alAgregarDatos={abrirAgregarDatos} />

      {fallo && (
        <div className="aviso-carga" role="alert">
          <i className="bi bi-exclamation-circle" aria-hidden="true" />
          No se pudieron cargar las parcelas.
          <button type="button" className="boton boton-secundario" onClick={() => setRecarga((n) => n + 1)}>
            Reintentar
          </button>
        </div>
      )}

      <section className="parcelas" aria-label="Parcelas">
        {parcelas.length > 0
          ? parcelas.map((parcela) => (
              <TarjetaParcela
                key={parcela.id_parcela}
                parcela={parcela}
                alEditar={(p) => setVentana({ tipo: 'editar', parcela: p })}
                alEliminar={(p) => setVentana({ tipo: 'eliminar', parcela: p })}
              />
            ))
          : Array.from({ length: TARJETAS_VACIAS }, (_, i) => <TarjetaVacia key={i} />)}
      </section>

      {(ventana?.tipo === 'nueva' || ventana?.tipo === 'editar') && (
        <VentanaParcela
          parcela={ventana.parcela}
          idProductor={idProductor}
          nombreProductor={datos?.productor?.nombre ?? usuario?.nombre}
          alCerrar={cerrar}
          alGuardar={recargar}
        />
      )}
      {ventana?.tipo === 'eliminar' && (
        <VentanaEliminarParcela parcela={ventana.parcela} alCerrar={cerrar} alEliminar={recargar} />
      )}
      {ventana?.tipo === 'agregar' && <VentanaAgregarDatos sensores={sensores} alCerrar={cerrar} alGuardar={recargar} />}
    </>
  )
}
