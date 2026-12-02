"""DELETE /parcelas/{id}: elimina una parcela.

- El administrador puede eliminar cualquier parcela; un productor, solo las suyas.
Si la parcela todavía tiene sensores o ciclos de siembra responde 409
(la llave foránea lo impide). Si no existe (o no es del productor) responde 404.
"""
from psycopg2 import errors

from common.api import endpoint, id_de_ruta
from common.rds import obtener_conexion, transaccion
from common.respuestas import error, respuesta

ERRORES = {
    errors.ForeignKeyViolation: (409, "La parcela tiene sensores o ciclos de siembra. Elimínalos primero.")
}


@endpoint()
def lambda_handler(evento, contexto, sesion):
    id_parcela = id_de_ruta(evento, "de la parcela")
    sql, valores = "DELETE FROM parcelas WHERE id_parcela = %s", [id_parcela]
    if not sesion.es_admin:
        sql, valores = sql + " AND id_productor = %s", valores + [sesion.id_productor]

    with transaccion(obtener_conexion, "No se pudo eliminar la parcela.", ERRORES) as cursor:
        cursor.execute(sql + " RETURNING id_parcela", valores)
        fila = cursor.fetchone()

    if fila is None:
        return error(404, "No existe una parcela con ese id.")
    return respuesta(200, {"mensaje": "Parcela eliminada"})
