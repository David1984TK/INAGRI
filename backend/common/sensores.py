"""Consultas de sensores en RDS que usan las Lambdas de lecturas (DynamoDB).

Las lecturas viven en DynamoDB, pero quién es dueño de cada sensor vive en RDS
(sensores -> parcelas -> productor). Antes de guardar o mostrar lecturas se revisa aquí
que el sensor exista y de qué productor es.
"""

SQL_PRODUCTOR_DEL_SENSOR = """
    SELECT p.id_productor
    FROM sensores s
    JOIN parcelas p ON p.id_parcela = s.id_parcela
    WHERE s.id_sensor = %s
"""

SENSOR_NO_EXISTE = "El sensor no existe."


def productor_del_sensor(cursor, id_sensor):
    """Regresa el id_productor dueño del sensor, o None si el sensor no existe."""
    cursor.execute(SQL_PRODUCTOR_DEL_SENSOR, [id_sensor])
    fila = cursor.fetchone()
    return fila["id_productor"] if fila else None
