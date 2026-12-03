"""POST /parcelas: registra una parcela de un productor y, si se manda, su ciclo de siembra.

Cuerpo: id_productor, nombre y superficie_ha (obligatorios), ubicacion (opcional) y
ciclo (opcional): {id_cultivo, fecha_siembra, fecha_cosecha_estimada?, estado?}, fechas AAAA-MM-DD.
- El administrador la puede registrar para cualquier productor.
- Un productor solo para él mismo; si no manda id_productor se usa el suyo.
La parcela y el ciclo se guardan en la misma transacción: si algo falla, no queda ninguno.
404 si el productor o el cultivo no existen.
"""
from psycopg2 import errors

from common.api import ErrorHttp, SolicitudInvalida, endpoint, exigir
from common.catalogo import (
    COLUMNAS_PARCELA,
    fila_publica,
    guardar_ciclo,
    separar_ciclo,
    sql_insertar,
    validar_parcela,
)
from common.rds import obtener_conexion, transaccion
from common.respuestas import respuesta
from common.validaciones import leer_cuerpo

ERRORES = {errors.ForeignKeyViolation: (404, "No existe un productor con ese id_productor.")}
SIN_CULTIVO = "No existe un cultivo con ese id_cultivo."


@endpoint()
def lambda_handler(evento, contexto, sesion):
    datos, ciclo, problema = separar_ciclo(leer_cuerpo(evento))
    if problema:
        raise SolicitudInvalida(problema)
    if not sesion.es_admin and datos.get("id_productor") is None:
        datos["id_productor"] = sesion.id_productor
    valores = exigir(validar_parcela(datos))
    sesion.exigir_dueno(valores["id_productor"])

    sql, parametros = sql_insertar("parcelas", valores, COLUMNAS_PARCELA)
    with transaccion(obtener_conexion, "No se pudo registrar la parcela.", ERRORES) as cursor:
        cursor.execute(sql, parametros)
        parcela = fila_publica(cursor.fetchone())
        if ciclo is not None:
            guardado = guardar_ciclo(cursor, parcela["id_parcela"], ciclo)
            if guardado is None:
                raise ErrorHttp(404, SIN_CULTIVO)  # deshace también la parcela
            parcela["ciclo"] = fila_publica(guardado)

    return respuesta(201, {"mensaje": "Parcela registrada", "parcela": parcela})
