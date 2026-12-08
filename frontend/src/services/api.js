// Cliente de la API de INAGRI (API Gateway en AWS, o scripts/servidorLocal.py en local).
// La URL base va en frontend/.env como VITE_API_URL (ver .env.example). No poner secretos
// en variables VITE_: terminan dentro del código que descarga el navegador.

import { borrarSesion, leerSesionGuardada } from './almacenSesion'

const URL_API = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '')

// Error con el mensaje en español que manda la API ({ "error": "..." }) y su código HTTP.
export class ErrorApi extends Error {
  constructor(mensaje, estado) {
    super(mensaje)
    this.name = 'ErrorApi'
    this.estado = estado
  }
}

// Hace una petición JSON. Si hay sesión, manda el token en Authorization: Bearer.
// Regresa el cuerpo de la respuesta o lanza ErrorApi.
export async function peticion(metodo, ruta, cuerpo) {
  if (!URL_API) {
    throw new ErrorApi('Falta configurar VITE_API_URL en frontend/.env.', 0)
  }

  const encabezados = { 'Content-Type': 'application/json' }
  const token = leerSesionGuardada()?.token
  if (token) encabezados.Authorization = `Bearer ${token}`

  let respuesta
  try {
    respuesta = await fetch(URL_API + ruta, {
      method: metodo,
      headers: encabezados,
      body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
    })
  } catch {
    throw new ErrorApi('No se pudo conectar con el servidor. Revisa tu conexión e intenta de nuevo.', 0)
  }

  const datos = await respuesta.json().catch(() => null)
  // Sesión que la API ya no acepta (token vencido, firmado con otra llave o cuenta dada de baja):
  // se borra y se manda al login. El login y el registro no cuentan: ahí un 401 es "datos incorrectos".
  if (respuesta.status === 401 && token && !ruta.startsWith('/auth/')) {
    borrarSesion()
    window.location.assign('/login')
  }
  if (!respuesta.ok) {
    throw new ErrorApi(datos?.error || 'Ocurrió un error. Intenta de nuevo.', respuesta.status)
  }
  return datos
}

// Mensaje para mostrar al usuario: el de la API si lo hay; si es otro tipo de error
// (un fallo del código), uno genérico, para no enseñar detalles técnicos.
export function mensajeDeError(error, porDefecto = 'Intenta de nuevo en un momento.') {
  return error instanceof ErrorApi ? error.message : porDefecto
}
