"""GET /sensores/{id}/lecturas: consulta las lecturas de un sensor en un rango.

Parámetros opcionales (query string):
  horas        últimas N horas, de 1 a 168. Por defecto 24.
  desde, hasta rango en ISO 8601 (para el botón "Rango"). Si se manda desde, se
               ignora horas. Si no se manda hasta, se usa la hora actual.

Es un solo Query a DynamoDB: llave de partición id_sensor y rango sobre fecha_hora.
Pide sesión (administrador o productor). Antes de consultar se revisa en RDS que el sensor
exista (404 si no) y que sea del productor que pregunta (403 si es de otro). El administrador
puede ver cualquier sensor.
"""
from datetime import datetime, timedelta, timezone

from common.api import ErrorHttp, SolicitudInvalida, endpoint, id_de_ruta
from common.dynamo import obtener_tabla, operacion
from common.fechas import formatear_fecha, parsear_fecha
from common.lecturas import lectura_publica
from common.monitoreo import consultar_rango
from common.rds import obtener_conexion, transaccion
from common.respuestas import respuesta
from common.sensores import SENSOR_NO_EXISTE, productor_del_sensor

HORAS_POR_DEFECTO = 24
HORAS_MAXIMAS = 168
DIAS_MAXIMOS_RANGO = 31


def calcular_rango(parametros, ahora):
    """Regresa (desde, hasta, None) o (None, None, mensaje) si hay un error."""
    if parametros.get("desde") is not None:
        desde = parsear_fecha(parametros["desde"])
        if desde is None:
            return None, None, "desde debe tener formato ISO 8601, por ejemplo 2026-11-01T00:00:00Z."
        hasta = ahora
        if parametros.get("hasta") is not None:
            hasta = parsear_fecha(parametros["hasta"])
            if hasta is None:
                return None, None, "hasta debe tener formato ISO 8601, por ejemplo 2026-11-02T00:00:00Z."
        if desde >= hasta:
            return None, None, "desde debe ser anterior a hasta."
        if hasta - desde > timedelta(days=DIAS_MAXIMOS_RANGO):
            return None, None, f"El rango no puede ser mayor a {DIAS_MAXIMOS_RANGO} días."
        return desde, hasta, None

    if parametros.get("hasta") is not None:
        return None, None, "Si mandas hasta, también tienes que mandar desde."

    horas = parametros.get("horas", HORAS_POR_DEFECTO)
    try:
        horas = int(horas)
    except (TypeError, ValueError):
        return None, None, "horas debe ser un número entero."
    if not 1 <= horas <= HORAS_MAXIMAS:
        return None, None, f"horas debe estar entre 1 y {HORAS_MAXIMAS}."
    return ahora - timedelta(hours=horas), ahora, None


@endpoint()
def lambda_handler(evento, contexto, sesion):
    id_sensor = id_de_ruta(evento, "del sensor")
    ahora = datetime.now(timezone.utc)
    desde, hasta, problema = calcular_rango(evento.get("queryStringParameters") or {}, ahora)
    if problema:
        raise SolicitudInvalida(problema)

    with transaccion(obtener_conexion, "No se pudo consultar el sensor.") as cursor:
        id_productor = productor_del_sensor(cursor, id_sensor)
    if id_productor is None:
        raise ErrorHttp(404, SENSOR_NO_EXISTE)
    sesion.exigir_dueno(id_productor)

    desde_texto, hasta_texto = formatear_fecha(desde), formatear_fecha(hasta)
    with operacion("No se pudieron consultar las lecturas."):
        items = consultar_rango(obtener_tabla(), id_sensor, desde_texto, hasta_texto)

    lecturas = [lectura_publica(item) for item in items]
    return respuesta(
        200,
        {
            "id_sensor": id_sensor,
            "desde": desde_texto,
            "hasta": hasta_texto,
            "total": len(lecturas),
            "lecturas": lecturas,
        },
    )
