"""DELETE /sensores/{id}/lecturas/{fechaHora}: elimina una lectura.

El administrador puede eliminar cualquiera. Un productor, solo las lecturas manuales
que registró él. Si la lectura no existe (o no es suya) responde 404.
"""
from common.api import SolicitudInvalida, endpoint
from common.dynamo import obtener_tabla, operacion
from common.lecturas import NO_EXISTE, condicion_de_dueno
from common.respuestas import respuesta
from common.validaciones import leer_llave_lectura


@endpoint()
def lambda_handler(evento, contexto, sesion):
    id_sensor, fecha_hora, problema = leer_llave_lectura(evento)
    if problema:
        raise SolicitudInvalida(problema)
    condicion, valores = condicion_de_dueno(sesion)

    with operacion("No se pudo eliminar la lectura.", si_no_cumple=(404, NO_EXISTE)):
        obtener_tabla().delete_item(
            Key={"id_sensor": id_sensor, "fecha_hora": fecha_hora},
            ConditionExpression=condicion,
            **({"ExpressionAttributeValues": valores} if valores else {}),
        )

    return respuesta(200, {"mensaje": "Lectura eliminada"})
