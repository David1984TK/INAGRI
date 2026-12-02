"""POST /parcelas: registra una parcela de un productor.

Cuerpo: id_productor, nombre y superficie_ha (obligatorios), ubicacion (opcional).
- El administrador la puede registrar para cualquier productor.
- Un productor solo para él mismo; si no manda id_productor se usa el suyo.
Si el productor no existe responde 404.
"""
from psycopg2 import errors

from common.api import endpoint, exigir
from common.catalogo import COLUMNAS_PARCELA, fila_publica, sql_insertar, validar_parcela
from common.rds import obtener_conexion, transaccion
from common.respuestas import respuesta
from common.validaciones import leer_cuerpo

ERRORES = {errors.ForeignKeyViolation: (404, "No existe un productor con ese id_productor.")}


@endpoint()
def lambda_handler(evento, contexto, sesion):
    datos = leer_cuerpo(evento)
    if not sesion.es_admin and datos.get("id_productor") is None:
        datos["id_productor"] = sesion.id_productor
    valores = exigir(validar_parcela(datos))
    sesion.exigir_dueno(valores["id_productor"])

    sql, parametros = sql_insertar("parcelas", valores, COLUMNAS_PARCELA)
    with transaccion(obtener_conexion, "No se pudo registrar la parcela.", ERRORES) as cursor:
        cursor.execute(sql, parametros)
        fila = cursor.fetchone()

    return respuesta(201, {"mensaje": "Parcela registrada", "parcela": fila_publica(fila)})
