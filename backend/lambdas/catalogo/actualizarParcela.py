"""PUT /parcelas/{id}: modifica los datos de una parcela.

Se puede mandar cualquiera de estos campos: id_productor, nombre, ubicacion, superficie_ha.
- El administrador puede modificar cualquier parcela y cambiarla de productor.
- Un productor solo sus parcelas, y no las puede pasar a otro productor.
Si la parcela no existe (o no es del productor) responde 404.
Si se cambia id_productor y ese productor no existe responde 404.
"""
from psycopg2 import errors

from common.api import endpoint, exigir, id_de_ruta
from common.catalogo import COLUMNAS_PARCELA, fila_publica, sql_actualizar, validar_parcela
from common.rds import obtener_conexion, transaccion
from common.respuestas import error, respuesta
from common.validaciones import leer_cuerpo

ERRORES = {errors.ForeignKeyViolation: (404, "No existe un productor con ese id_productor.")}


@endpoint()
def lambda_handler(evento, contexto, sesion):
    id_parcela = id_de_ruta(evento, "de la parcela")
    cambios = exigir(validar_parcela(leer_cuerpo(evento), parcial=True))
    if "id_productor" in cambios:
        sesion.exigir_dueno(cambios["id_productor"])

    # El productor solo actualiza filas suyas: la condición va en el mismo UPDATE.
    condiciones = {"id_parcela": id_parcela}
    if not sesion.es_admin:
        condiciones["id_productor"] = sesion.id_productor
    sql, parametros = sql_actualizar("parcelas", cambios, condiciones, COLUMNAS_PARCELA)

    with transaccion(obtener_conexion, "No se pudo actualizar la parcela.", ERRORES) as cursor:
        cursor.execute(sql, parametros)
        fila = cursor.fetchone()

    if fila is None:
        return error(404, "No existe una parcela con ese id.")
    return respuesta(200, {"mensaje": "Parcela actualizada", "parcela": fila_publica(fila)})
