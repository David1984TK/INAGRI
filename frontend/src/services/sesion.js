// Sesión del usuario: iniciar sesión, crear cuenta, cambiar la contraseña temporal y salir.
// Endpoints del back (backend/README.md):
//   POST /auth/login       { correo, contrasena }                         -> { token, usuario }
//   POST /auth/registro    { nombre, correo, contrasena, telefono?, comunidad? } -> { token, usuario }
//   PUT  /auth/contrasena  { contrasena_actual, contrasena_nueva }        -> { token }
// usuario = { id_usuario, nombre, correo, rol, id_productor, debe_cambiar_contrasena }

import { borrarSesion, guardarSesion, leerSesionGuardada } from './almacenSesion'
import { peticion } from './api'

export function obtenerUsuario() {
  return leerSesionGuardada()?.usuario ?? null
}

// true si puede usar la app; false si no hay sesión o si aún debe cambiar su contraseña temporal.
export function sesionCompleta() {
  const usuario = obtenerUsuario()
  return Boolean(usuario) && !usuario.debe_cambiar_contrasena
}

export async function iniciarSesion(correo, contrasena) {
  const sesion = await peticion('POST', '/auth/login', { correo, contrasena })
  guardarSesion(sesion)
  return sesion.usuario
}

export async function crearCuenta({ nombre, correo, contrasena, telefono, comunidad }) {
  const sesion = await peticion('POST', '/auth/registro', {
    nombre,
    correo,
    contrasena,
    // Los opcionales vacíos no se mandan.
    ...(telefono ? { telefono } : {}),
    ...(comunidad ? { comunidad } : {}),
  })
  guardarSesion(sesion)
  return sesion.usuario
}

// Para quien entró con contraseña temporal. La API regresa un token nuevo, ya sin restricción.
export async function cambiarContrasena(contrasenaActual, contrasenaNueva) {
  const { token } = await peticion('PUT', '/auth/contrasena', {
    contrasena_actual: contrasenaActual,
    contrasena_nueva: contrasenaNueva,
  })
  const usuario = { ...obtenerUsuario(), debe_cambiar_contrasena: false }
  guardarSesion({ token, usuario })
  return usuario
}

// Actualiza los datos del usuario guardados en la sesión (por ejemplo, tras editar su perfil),
// sin tocar el token.
export function actualizarUsuarioGuardado(cambios) {
  const sesion = leerSesionGuardada()
  if (!sesion) return null
  const usuario = { ...sesion.usuario, ...cambios }
  guardarSesion({ token: sesion.token, usuario })
  return usuario
}

export function cerrarSesion() {
  borrarSesion()
}

// Mismas reglas que valida el back (common/seguridad.py): de 8 a 72 caracteres,
// con al menos una letra y un número.
export function reglasContrasena(contrasena, confirmacion) {
  return [
    { texto: '8 caracteres o más', cumple: contrasena.length >= 8 && contrasena.length <= 72 },
    { texto: 'Al menos una letra y un número', cumple: /\p{L}/u.test(contrasena) && /\d/.test(contrasena) },
    { texto: 'Las contraseñas coinciden', cumple: contrasena.length > 0 && contrasena === confirmacion },
  ]
}

export function iniciales(nombre) {
  if (!nombre) return '?'
  return nombre
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((parte) => parte[0].toUpperCase())
    .join('')
}
