"""POST /productores: registra un productor y su cuenta de acceso (pantalla de Altas).

Solo el administrador.
Cuerpo: nombre y correo (obligatorios), telefono, comunidad y estatus ('activo' o 'inactivo').

En una sola transacción se crean dos registros en RDS:
  - productores: los datos del productor.
  - usuarios: su cuenta con rol productor, el mismo correo y una contraseña temporal.
La contraseña temporal se regresa UNA sola vez en la respuesta, para que el administrador
se la entregue al productor. Al entrar por primera vez, el sistema le pide cambiarla.
"""
from psycopg2 import errors

from common.api import ADMIN, endpoint, exigir
from common.catalogo import COLUMNAS_PRODUCTOR, fila_publica, sql_insertar, validar_productor
from common.rds import obtener_conexion, transaccion
from common.respuestas import respuesta
from common.seguridad import cifrar_contrasena, generar_contrasena_temporal
from common.validaciones import leer_cuerpo

SQL_USUARIO = """
    INSERT INTO usuarios (nombre, correo, hash_contrasena, rol, id_productor, debe_cambiar_contrasena)
    VALUES (%s, %s, %s, 'productor', %s, TRUE)
"""
ERRORES = {errors.UniqueViolation: (409, "Ya existe una cuenta con ese correo.")}


@endpoint(roles=(ADMIN,))
def lambda_handler(evento, contexto, sesion):
    valores = exigir(validar_productor(leer_cuerpo(evento)))
    sql, parametros = sql_insertar("productores", valores, COLUMNAS_PRODUCTOR)
    contrasena_temporal = generar_contrasena_temporal()

    with transaccion(obtener_conexion, "No se pudo registrar el productor.", ERRORES) as cursor:
        cursor.execute(sql, parametros)
        fila = cursor.fetchone()
        cursor.execute(
            SQL_USUARIO,
            [fila["nombre"], fila["correo"], cifrar_contrasena(contrasena_temporal), fila["id_productor"]],
        )

    return respuesta(
        201,
        {
            "mensaje": "Productor registrado",
            "productor": fila_publica(fila),
            "acceso": {"correo": fila["correo"], "contrasena_temporal": contrasena_temporal},
        },
    )
