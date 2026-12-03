"""GET /productores/{id}/parcelas: pantalla Mis parcelas.

Es una de las operaciones mínimas del tema 5. Junta datos de las dos bases:
- RDS: el productor, sus parcelas, el ciclo de siembra en curso, el cultivo con su
  rango ideal y los sensores de cada parcela.
- DynamoDB: la última lectura de cada sensor.

Por cada parcela regresa el cultivo y el avance del ciclo, los sensores en línea,
el promedio de la última lectura y si "Requiere atención" (alertas). Arriba va un
resumen con el total de parcelas, sensores en línea y parcelas con alerta.
404 si el productor no existe. El administrador ve cualquier productor; un productor, solo el suyo (403).
"""
from collections import defaultdict

from common.api import endpoint, id_de_ruta
from common.catalogo import fila_publica
from common.dynamo import obtener_tabla, operacion
from common.monitoreo import (
    REQUIERE_ATENCION,
    ahora_utc,
    estado_parcela,
    lecturas_recientes,
    rango_ideal,
    resumen_ciclo,
    tendencia,
    ultimas_lecturas,
)
from common.rds import obtener_conexion, transaccion
from common.respuestas import error, respuesta

SQL_PRODUCTOR = (
    "SELECT id_productor, nombre, comunidad, estatus FROM productores WHERE id_productor = %s"
)
# LATERAL: por cada parcela trae solo su ciclo actual: el en curso o, si no hay, el planeado más reciente.
SQL_PARCELAS = """
    SELECT pa.id_parcela, pa.nombre, pa.ubicacion, pa.superficie_ha,
           c.id_ciclo, c.id_cultivo, c.estado AS estado_ciclo, c.fecha_siembra, c.fecha_cosecha_estimada,
           cu.nombre AS cultivo, cu.humedad_min, cu.humedad_max, cu.temp_min, cu.temp_max
    FROM parcelas pa
    LEFT JOIN LATERAL (
        SELECT cs.id_ciclo, cs.id_cultivo, cs.fecha_siembra, cs.fecha_cosecha_estimada, cs.estado
        FROM ciclos_siembra cs
        WHERE cs.id_parcela = pa.id_parcela AND cs.estado IN ('planeado', 'en_curso')
        ORDER BY (cs.estado = 'en_curso') DESC, cs.fecha_siembra DESC
        LIMIT 1
    ) c ON TRUE
    LEFT JOIN cultivos cu ON cu.id_cultivo = c.id_cultivo
    WHERE pa.id_productor = %s
    ORDER BY pa.id_parcela
"""
SQL_SENSORES = """
    SELECT s.id_sensor, s.id_parcela, s.descripcion, s.estatus
    FROM sensores s
    JOIN parcelas pa ON pa.id_parcela = s.id_parcela
    WHERE pa.id_productor = %s
    ORDER BY s.id_sensor
"""


ERROR_LECTURAS = "No se pudieron consultar las lecturas de los sensores."


@endpoint()
def lambda_handler(evento, contexto, sesion):
    id_productor = id_de_ruta(evento, "del productor")
    sesion.exigir_dueno(id_productor)

    with transaccion(obtener_conexion, "No se pudieron consultar las parcelas.") as cursor:
        cursor.execute(SQL_PRODUCTOR, [id_productor])
        productor = cursor.fetchone()
        if productor is None:
            return error(404, "No existe un productor con ese id.")
        cursor.execute(SQL_PARCELAS, [id_productor])
        parcelas = cursor.fetchall()
        cursor.execute(SQL_SENSORES, [id_productor])
        sensores = cursor.fetchall()

    ahora = ahora_utc()
    ids_sensores = [s["id_sensor"] for s in sensores]
    with operacion(ERROR_LECTURAS):
        tabla = obtener_tabla()
        lecturas = ultimas_lecturas(tabla, ids_sensores)
        recientes = lecturas_recientes(tabla, ids_sensores, ahora)

    # Se agrupan los sensores por parcela una sola vez (antes se recorría la lista por cada parcela).
    sensores_por_parcela = defaultdict(list)
    for sensor in sensores:
        sensores_por_parcela[sensor["id_parcela"]].append(sensor)

    lista = []
    for fila in parcelas:
        rango = rango_ideal(fila)
        sensores_parcela = sensores_por_parcela[fila["id_parcela"]]
        estado, _ = estado_parcela(sensores_parcela, lecturas, ahora, rango)
        lista.append(
            {
                "id_parcela": fila["id_parcela"],
                "nombre": fila["nombre"],
                "ubicacion": fila["ubicacion"],
                "superficie_ha": fila["superficie_ha"],
                "ciclo": resumen_ciclo(fila),
                "rango_ideal": rango,
                **estado,
                # Promedio por hora de las últimas 24 h, para las minigráficas de la tarjeta.
                "tendencia": tendencia(recientes, [s["id_sensor"] for s in sensores_parcela], ahora),
            }
        )

    resumen = {
        "parcelas": len(lista),
        "sensores_total": sum(p["sensores"]["total"] for p in lista),
        "sensores_en_linea": sum(p["sensores"]["en_linea"] for p in lista),
        "parcelas_con_alerta": sum(1 for p in lista if p["estado"] == REQUIERE_ATENCION),
    }
    return respuesta(
        200,
        {"productor": fila_publica(productor), "resumen": resumen, "total": len(lista), "parcelas": lista},
    )
