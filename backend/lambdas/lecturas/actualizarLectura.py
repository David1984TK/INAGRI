"""PUT /sensores/{id}/lecturas/{fechaHora}: corrige la humedad y/o la temperatura.

Solo se pueden modificar esos dos campos. Si la lectura no existe responde 404
(la condición evita que un update cree una lectura nueva por accidente).
El administrador puede corregir cualquiera; un productor, solo las lecturas manuales
que registró él (si no es suya también responde 404).
"""
from common.api import SolicitudInvalida, endpoint, exigir
from common.dynamo import obtener_tabla, operacion
from common.lecturas import NO_EXISTE, condicion_de_dueno, lectura_publica
from common.respuestas import respuesta
from common.validaciones import (
    leer_cuerpo,
    leer_llave_lectura,
    validar_humedad,
    validar_temperatura,
)

VALIDADORES = {"humedad": validar_humedad, "temperatura": validar_temperatura}


def validar(datos):
    """Regresa (cambios, None) o (None, mensaje)."""
    no_permitidos = sorted(set(datos) - set(VALIDADORES))
    if no_permitidos:
        return None, "Solo se pueden modificar humedad y temperatura. No permitidos: " + ", ".join(no_permitidos) + "."

    cambios = {}
    for campo, validador in VALIDADORES.items():
        if campo in datos:
            valor, problema = validador(datos[campo])
            if problema:
                return None, problema
            cambios[campo] = valor

    if not cambios:
        return None, "Manda humedad, temperatura o ambas."
    return cambios, None


@endpoint()
def lambda_handler(evento, contexto, sesion):
    id_sensor, fecha_hora, problema = leer_llave_lectura(evento)
    if problema:
        raise SolicitudInvalida(problema)
    cambios = exigir(validar(leer_cuerpo(evento)))
    condicion, valores_condicion = condicion_de_dueno(sesion)

    with operacion("No se pudo actualizar la lectura.", si_no_cumple=(404, NO_EXISTE)):
        resultado = obtener_tabla().update_item(
            Key={"id_sensor": id_sensor, "fecha_hora": fecha_hora},
            UpdateExpression="SET " + ", ".join(f"{campo} = :{campo}" for campo in cambios),
            ExpressionAttributeValues={
                **{f":{campo}": valor for campo, valor in cambios.items()},
                **valores_condicion,
            },
            ConditionExpression=condicion,
            ReturnValues="ALL_NEW",
        )

    return respuesta(
        200,
        {"mensaje": "Lectura actualizada", "lectura": lectura_publica(resultado["Attributes"])},
    )
