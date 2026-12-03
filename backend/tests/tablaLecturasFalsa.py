"""Tabla falsa de DynamoDB para las pruebas de monitoreo: solo implementa query.

Entiende las dos consultas que usa el back: por sensor (Key("id_sensor").eq(x)) y por
sensor y rango de fechas (... & Key("fecha_hora").between(desde, hasta)).
"""


def _condiciones(expresion):
    """Regresa (id_sensor, desde, hasta) de una KeyConditionExpression."""
    datos = expresion.get_expression()
    if datos["operator"] == "AND":
        igual, entre = (parte.get_expression() for parte in datos["values"])
        return igual["values"][1], entre["values"][1], entre["values"][2]
    return datos["values"][1], None, None


class TablaLecturasFalsa:
    def __init__(self, lecturas=None, error=None):
        """lecturas: {id_sensor: [lecturas]} (en cualquier orden)."""
        self.lecturas = lecturas or {}
        self.error = error
        self.consultas = []

    def query(self, KeyConditionExpression, ScanIndexForward=True, Limit=None, ExclusiveStartKey=None):
        if self.error:
            raise self.error
        id_sensor, desde, hasta = _condiciones(KeyConditionExpression)
        self.consultas.append(
            {"id_sensor": id_sensor, "descendente": not ScanIndexForward, "limite": Limit, "desde": desde}
        )
        elementos = [
            lectura
            for lectura in self.lecturas.get(id_sensor, [])
            if desde is None or desde <= lectura["fecha_hora"] <= hasta
        ]
        elementos.sort(key=lambda l: l["fecha_hora"], reverse=not ScanIndexForward)
        if Limit is not None:
            elementos = elementos[:Limit]
        return {"Items": elementos}
