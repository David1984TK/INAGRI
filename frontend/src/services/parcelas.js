// Servicios de Mis parcelas y Detalle de parcela, conectados a la API (backend/README.md).
// Todas las peticiones llevan el token de la sesión (ver api.js).

import { peticion } from './api'

const SIN_PARCELAS = { productor: null, resumen: null, total: 0, parcelas: [] }

// GET /productores/{idProductor}/parcelas
// Regresa { productor, resumen, total, parcelas }. Cada parcela trae ciclo, sensores,
// ultima_lectura, estado ('optima' | 'requiere_atencion' | 'sin_datos'), alertas y
// tendencia: { humedad: [], temperatura: [] } (promedio por hora de las últimas 24 h).
// El administrador no tiene id_productor: para él la lista queda vacía.
export async function obtenerMisParcelas(idProductor) {
  if (!idProductor) return SIN_PARCELAS
  return peticion('GET', `/productores/${idProductor}/parcelas`)
}

// GET /productores  ->  [{ id_productor, nombre, estatus, total_parcelas, ... }]
// Solo para el administrador: elige de quién ver las parcelas en Mis parcelas.
export async function obtenerProductores() {
  const { productores } = await peticion('GET', '/productores')
  return productores
}

// GET /parcelas  ->  [{ id_parcela, nombre, productor, total_sensores, ... }]
// El administrador recibe todas; un productor, solo las suyas (pantalla Lecturas).
export async function obtenerParcelas() {
  const { parcelas } = await peticion('GET', '/parcelas')
  return parcelas
}

// GET /parcelas/{idParcela}/sensores  ->  { parcela, sensores } (pantalla Detalle de parcela).
export function obtenerDetalleParcela(idParcela) {
  return peticion('GET', `/parcelas/${idParcela}/sensores`)
}

// GET /sensores/{idSensor}/lecturas?horas=24  ->  { desde, hasta, total, lecturas: [{ fecha_hora, humedad, temperatura }] },
// la más reciente primero. Con `desde` (y opcionalmente `hasta`), en ISO 8601, se ignora `horas`.
// El back acepta de 1 a 168 horas y rangos de hasta 31 días.
export function obtenerLecturasSensor(idSensor, { horas = 24, desde, hasta } = {}) {
  const parametros = new URLSearchParams()
  if (desde) {
    parametros.set('desde', desde)
    if (hasta) parametros.set('hasta', hasta)
  } else {
    parametros.set('horas', horas)
  }
  return peticion('GET', `/sensores/${idSensor}/lecturas?${parametros}`)
}

// Sensores activos del productor, cada uno con { id_sensor, descripcion, estado, id_parcela, parcela }.
// Se arma con el detalle de cada una de sus parcelas.
export async function obtenerSensoresProductor(idProductor) {
  const { parcelas } = await obtenerMisParcelas(idProductor)
  const detalles = await Promise.all(parcelas.map((p) => obtenerDetalleParcela(p.id_parcela)))
  return detalles.flatMap(({ parcela, sensores }) =>
    sensores
      .filter((s) => s.estatus === 'activo')
      .map((s) => ({ ...s, id_parcela: parcela.id_parcela, parcela: parcela.nombre })),
  )
}

// GET /cultivos  ->  [{ id_cultivo, nombre, tipo, duracion_dias, ... }]
export async function obtenerCultivos() {
  const { cultivos } = await peticion('GET', '/cultivos')
  return cultivos
}

// Cuerpo de POST y PUT /parcelas. `ciclo` ({ id_cultivo, fecha_siembra, fecha_cosecha_estimada,
// estado }) se guarda junto con la parcela; null = no tocar el ciclo.
function cuerpoParcela({ id_productor, nombre, ubicacion, superficie_ha, ciclo }) {
  return {
    ...(id_productor ? { id_productor } : {}),
    nombre,
    ubicacion,
    superficie_ha,
    ...(ciclo ? { ciclo } : {}),
  }
}

// POST /parcelas
export function crearParcela(datos) {
  return peticion('POST', '/parcelas', cuerpoParcela(datos))
}

// PUT /parcelas/{idParcela}  — mismos campos que crearParcela.
export function actualizarParcela(idParcela, datos) {
  return peticion('PUT', `/parcelas/${idParcela}`, cuerpoParcela(datos))
}

// DELETE /parcelas/{idParcela}  — borra también sus ciclos; 409 si todavía tiene sensores.
export function eliminarParcela(idParcela) {
  return peticion('DELETE', `/parcelas/${idParcela}`)
}

// POST /lecturas  (lectura manual; el back la guarda con origen 'manual' y quién la registró)
// Una lectura guarda humedad y temperatura juntas, a una misma hora (fecha_hora).
export function registrarLectura({ id_sensor, id_parcela, humedad, temperatura, fecha_hora }) {
  return peticion('POST', '/lecturas', {
    id_sensor,
    humedad,
    temperatura,
    fecha_hora,
    ...(id_parcela ? { id_parcela } : {}),
  })
}
