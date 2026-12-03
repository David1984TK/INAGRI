"""POST /auth/registro: crea una cuenta de productor desde la pantalla de login.

No pide sesión: es para quien todavía no tiene cuenta.
Cuerpo: {"nombre", "correo", "contrasena"} obligatorios; "telefono" y "comunidad" opcionales.

En una sola transacción se crean dos registros en RDS:
  - productores: los datos del productor, con estatus activo.
  - usuarios: su cuenta con rol productor y la contraseña que eligió (cifrada con scrypt).
Solo se pueden crear cuentas de productor; los administradores no se registran aquí.

Respuesta 201: lo mismo que el login ({ token, usuario }), para que entre de inmediato.
409 si el correo ya tiene cuenta. 400 si falta algo o la contraseña no cumple las reglas
(de 8 a 72 caracteres, con al menos una letra y un número).
"""
from psycopg2 import errors

from common.api import SolicitudInvalida, endpoint, exigir
from common.catalogo import COLUMNAS_PRODUCTOR, sql_insertar, validar_productor
from common.rds import obtener_conexion, transaccion
from common.respuestas import respuesta
from common.seguridad import cifrar_contrasena, datos_sesion, validar_contrasena_nueva
from common.validaciones import leer_cuerpo

SQL_USUARIO = """
    INSERT INTO usuarios (nombre, correo, hash_contrasena, rol, id_productor, debe_cambiar_contrasena)
    VALUES (%s, %s, %s, 'productor', %s, FALSE)
    RETURNING id_usuario, nombre, correo, rol, id_productor, debe_cambiar_contrasena
"""
ERRORES = {errors.UniqueViolation: (409, "Ya existe una cuenta con ese correo.")}


def _validar(datos):
    """Separa la contraseña de los datos del productor y valida todo. Lanza 400 si algo falla."""
    datos = dict(datos)
    contrasena = datos.pop("contrasena", None)
    if "estatus" in datos:
        raise SolicitudInvalida("Campos no permitidos: estatus.")
    productor = exigir(validar_productor(datos))
    problema = validar_contrasena_nueva(contrasena)
    if problema:
        raise SolicitudInvalida(problema)
    return productor, contrasena


@endpoint(publico=True)
def lambda_handler(evento, contexto, sesion):
    productor, contrasena = _validar(leer_cuerpo(evento))
    sql, parametros = sql_insertar("productores", productor, COLUMNAS_PRODUCTOR)

    with transaccion(obtener_conexion, "No se pudo crear la cuenta.", ERRORES) as cursor:
        cursor.execute(sql, parametros)
        fila = cursor.fetchone()
        cursor.execute(
            SQL_USUARIO,
            [fila["nombre"], fila["correo"], cifrar_contrasena(contrasena), fila["id_productor"]],
        )
        usuario = cursor.fetchone()

    return respuesta(201, {"mensaje": "Cuenta creada", **datos_sesion(usuario)})
