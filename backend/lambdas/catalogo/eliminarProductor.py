"""DELETE /productores/{id}: elimina un productor. Solo el administrador.

Si el productor todavía tiene parcelas responde 409: primero hay que eliminar
o reasignar sus parcelas (la llave foránea lo impide).
Al eliminarlo se elimina también su cuenta de acceso (ON DELETE CASCADE en usuarios).
"""
from psycopg2 import errors

from common.api import ADMIN, endpoint, id_de_ruta
from common.rds import obtener_conexion, transaccion
from common.respuestas import error, respuesta

ERRORES = {
    errors.ForeignKeyViolation: (
        409,
        "El productor tiene parcelas registradas. Elimínalas o reasígnalas primero.",
    )
}


@endpoint(roles=(ADMIN,))
def lambda_handler(evento, contexto, sesion):
    id_productor = id_de_ruta(evento, "del productor")

    with transaccion(obtener_conexion, "No se pudo eliminar el productor.", ERRORES) as cursor:
        cursor.execute(
            "DELETE FROM productores WHERE id_productor = %s RETURNING id_productor", [id_productor]
        )
        fila = cursor.fetchone()

    if fila is None:
        return error(404, "No existe un productor con ese id.")
    return respuesta(200, {"mensaje": "Productor eliminado"})
