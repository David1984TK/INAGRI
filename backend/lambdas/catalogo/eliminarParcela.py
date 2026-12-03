"""DELETE /parcelas/{id}: elimina una parcela junto con sus ciclos de siembra.

- El administrador puede eliminar cualquier parcela; un productor, solo las suyas.
Los ciclos de siembra se borran con la parcela (son parte de ella). Si la parcela todavía
tiene sensores asignados responde 409 y no se borra nada: los sensores son equipo físico
y primero hay que retirarlos o pasarlos a otra parcela. Si no existe (o no es del
productor) responde 404.
"""
from psycopg2 import errors

from common.api import endpoint, id_de_ruta
from common.rds import obtener_conexion, transaccion
from common.respuestas import error, respuesta

ERRORES = {
    errors.ForeignKeyViolation: (
        409,
        "La parcela tiene sensores asignados. Retíralos o pásalos a otra parcela primero.",
    )
}


@endpoint()
def lambda_handler(evento, contexto, sesion):
    id_parcela = id_de_ruta(evento, "de la parcela")
    filtro, valores = "id_parcela = %s", [id_parcela]
    if not sesion.es_admin:
        filtro, valores = filtro + " AND id_productor = %s", valores + [sesion.id_productor]

    with transaccion(obtener_conexion, "No se pudo eliminar la parcela.", ERRORES) as cursor:
        # Bloquea la parcela y confirma que existe (y que es suya) antes de tocar sus ciclos.
        cursor.execute(f"SELECT id_parcela FROM parcelas WHERE {filtro} FOR UPDATE", valores)
        if cursor.fetchone() is None:
            return error(404, "No existe una parcela con ese id.")
        cursor.execute("DELETE FROM ciclos_siembra WHERE id_parcela = %s", [id_parcela])
        # Si tiene sensores, este DELETE falla, la transacción se deshace y los ciclos regresan.
        cursor.execute("DELETE FROM parcelas WHERE id_parcela = %s", [id_parcela])

    return respuesta(200, {"mensaje": "Parcela eliminada"})
