"""PUT /auth/contrasena: el usuario con sesión iniciada cambia su contraseña.

Encabezado: Authorization: Bearer <token>
Cuerpo: {"contrasena_actual": "...", "contrasena_nueva": "..."}

Se usa sobre todo la primera vez que entra un productor, para cambiar la contraseña
temporal que le dio el administrador (debe_cambiar_contrasena = true). Es el único
endpoint que acepta un token de contraseña temporal. Responde un token nuevo, ya sin
esa restricción, para que el frontend lo guarde en lugar del anterior.
"""
from common.api import endpoint, exigir
from common.rds import obtener_conexion, transaccion
from common.respuestas import error, respuesta
from common.seguridad import (
    cifrar_contrasena,
    token_de_usuario,
    validar_contrasena_nueva,
    verificar_contrasena,
)
from common.validaciones import leer_cuerpo

SQL_USUARIO = "SELECT hash_contrasena FROM usuarios WHERE id_usuario = %s"
SQL_CAMBIAR = (
    "UPDATE usuarios SET hash_contrasena = %s, debe_cambiar_contrasena = FALSE WHERE id_usuario = %s"
)


def _validar(datos):
    actual = datos.get("contrasena_actual")
    nueva = datos.get("contrasena_nueva")
    if not isinstance(actual, str) or not actual:
        return None, "Escribe tu contraseña actual."
    problema = validar_contrasena_nueva(nueva)
    if problema:
        return None, problema
    if nueva == actual:
        return None, "La contraseña nueva debe ser distinta de la actual."
    return (actual, nueva), None


def _datos_token(sesion):
    return {"id_usuario": sesion.id_usuario, "rol": sesion.rol, "id_productor": sesion.id_productor}


@endpoint(permite_cambio_pendiente=True)
def lambda_handler(evento, contexto, sesion):
    actual, nueva = exigir(_validar(leer_cuerpo(evento)))

    with transaccion(obtener_conexion, "No se pudo cambiar la contraseña.") as cursor:
        cursor.execute(SQL_USUARIO, [sesion.id_usuario])
        usuario = cursor.fetchone()
        if usuario is None:
            return error(401, "Inicia sesión para continuar.")
        if not verificar_contrasena(actual, usuario["hash_contrasena"]):
            return error(400, "La contraseña actual no es correcta.")
        cursor.execute(SQL_CAMBIAR, [cifrar_contrasena(nueva), sesion.id_usuario])

    return respuesta(
        200,
        {"mensaje": "Contraseña actualizada", "token": token_de_usuario(_datos_token(sesion), False)},
    )
