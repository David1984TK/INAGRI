// Servicios de la pantalla Mi perfil, conectados a la API (backend/README.md).
//   GET /productores/{id}  ->  { productor: { id_productor, nombre, telefono, correo, comunidad, estatus,
//                                             fecha_alta, total_parcelas } }
//   PUT /productores/{id}  { nombre?, correo?, telefono? }  ->  { productor }
// El productor solo puede ver y cambiar sus propios datos, y no su estatus.
// La contraseña se cambia con cambiarContrasena() de sesion.js (PUT /auth/contrasena).

import { peticion } from './api'
import { actualizarUsuarioGuardado } from './sesion'

export async function obtenerPerfil(idProductor) {
  const { productor } = await peticion('GET', `/productores/${idProductor}`)
  return productor
}

// Manda solo los campos que cambiaron. Un teléfono vacío se manda como null para borrarlo.
// Si cambia el nombre o el correo, el back también actualiza la cuenta de acceso, así que
// se actualizan en la sesión guardada para que la barra muestre el nombre nuevo.
export async function actualizarPerfil(idProductor, cambios) {
  const cuerpo = { ...cambios }
  if ('telefono' in cuerpo && !cuerpo.telefono) cuerpo.telefono = null
  const { productor } = await peticion('PUT', `/productores/${idProductor}`, cuerpo)
  actualizarUsuarioGuardado({ nombre: productor.nombre, correo: productor.correo })
  return productor
}

// Mismas reglas que valida el back (common/catalogo.py).
const PATRON_CORREO = /^[^@\s]+@[^@\s]+\.[^@\s]+$/
const PATRON_TELEFONO = /^[0-9+\- ]{7,20}$/

export function validarPerfil({ nombre, correo, telefono }) {
  const errores = {}
  if (!nombre.trim()) errores.nombre = 'Escribe tu nombre.'
  else if (nombre.trim().length > 100) errores.nombre = 'Máximo 100 caracteres.'
  if (!correo.trim()) errores.correo = 'Escribe tu correo.'
  else if (!PATRON_CORREO.test(correo.trim())) errores.correo = 'El correo no tiene un formato válido.'
  if (telefono.trim() && !PATRON_TELEFONO.test(telefono.trim())) {
    errores.telefono = 'De 7 a 20 caracteres: números, espacios, + o -.'
  }
  return errores
}
