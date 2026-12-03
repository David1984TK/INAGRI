// Guarda la sesión ({ token, usuario }) en el navegador. Nunca se guarda la contraseña.
// El token dura 8 horas; si ya caducó, se borra y se trata como "sin sesión".

const LLAVE = 'inagri.sesion'

function caduco(token) {
  try {
    const cuerpo = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    const { exp } = JSON.parse(atob(cuerpo))
    return !exp || exp * 1000 <= Date.now()
  } catch {
    return true
  }
}

export function leerSesionGuardada() {
  try {
    const sesion = JSON.parse(localStorage.getItem(LLAVE))
    if (sesion?.token && !caduco(sesion.token)) return sesion
  } catch {
    // Valor dañado: se borra abajo.
  }
  localStorage.removeItem(LLAVE)
  return null
}

export function guardarSesion(sesion) {
  localStorage.setItem(LLAVE, JSON.stringify({ token: sesion.token, usuario: sesion.usuario }))
}

export function borrarSesion() {
  localStorage.removeItem(LLAVE)
}
