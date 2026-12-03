"""GET /cultivos: catálogo de cultivos (formulario de Nueva y Editar parcela).

Pide sesión (administrador o productor). Regresa cada cultivo con su duración aproximada,
que el frontend usa para calcular la fecha estimada de cosecha, y su rango ideal de
humedad y temperatura (el que marca "Requiere atención" en Mis parcelas).
"""
from common.api import endpoint
from common.catalogo import fila_publica
from common.rds import obtener_conexion, transaccion
from common.respuestas import respuesta

SQL_CULTIVOS = """
    SELECT id_cultivo, nombre, tipo, duracion_dias, humedad_min, humedad_max, temp_min, temp_max
    FROM cultivos
    ORDER BY nombre
"""


@endpoint()
def lambda_handler(evento, contexto, sesion):
    with transaccion(obtener_conexion, "No se pudieron consultar los cultivos.") as cursor:
        cursor.execute(SQL_CULTIVOS)
        cultivos = [fila_publica(fila) for fila in cursor.fetchall()]
    return respuesta(200, {"total": len(cultivos), "cultivos": cultivos})
