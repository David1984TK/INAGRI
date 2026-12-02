"""GET /parcelas y GET /parcelas/{id}: consulta parcelas en RDS.

- /parcelas        lista las parcelas, con el nombre del productor y el total de sensores.
                   El administrador ve todas; un productor, solo las suyas.
- /parcelas/{id}   regresa una, con la lista de sus sensores. 404 si no existe,
                   403 si es de otro productor.

Para la pantalla Mis parcelas usar GET /productores/{id}/parcelas
(Lambda obtenerParcelasProductor).
"""
from common.api import endpoint, id_de_ruta
from common.catalogo import fila_publica
from common.rds import obtener_conexion, transaccion
from common.respuestas import error, respuesta

SQL_LISTA = """
    SELECT pa.id_parcela, pa.id_productor, pr.nombre AS productor, pa.nombre, pa.ubicacion,
           pa.superficie_ha, pa.fecha_alta, COUNT(s.id_sensor) AS total_sensores
    FROM parcelas pa
    JOIN productores pr ON pr.id_productor = pa.id_productor
    LEFT JOIN sensores s ON s.id_parcela = pa.id_parcela
    {filtro}
    GROUP BY pa.id_parcela, pr.nombre
    ORDER BY pa.id_parcela
"""
SQL_SENSORES = """
    SELECT id_sensor, descripcion, estatus
    FROM sensores
    WHERE id_parcela = %s
    ORDER BY id_sensor
"""
MENSAJE_ERROR = "No se pudieron consultar las parcelas."


def _una(evento, sesion):
    id_parcela = id_de_ruta(evento, "de la parcela")
    with transaccion(obtener_conexion, MENSAJE_ERROR) as cursor:
        cursor.execute(SQL_LISTA.format(filtro="WHERE pa.id_parcela = %s"), [id_parcela])
        fila = cursor.fetchone()
        if fila is None:
            return error(404, "No existe una parcela con ese id.")
        sesion.exigir_dueno(fila["id_productor"])
        cursor.execute(SQL_SENSORES, [id_parcela])
        sensores = cursor.fetchall()

    parcela = fila_publica(fila)
    parcela["sensores"] = [fila_publica(s) for s in sensores]
    return respuesta(200, {"parcela": parcela})


def _lista(sesion):
    filtro, valores = ("", []) if sesion.es_admin else ("WHERE pa.id_productor = %s", [sesion.id_productor])
    with transaccion(obtener_conexion, MENSAJE_ERROR) as cursor:
        cursor.execute(SQL_LISTA.format(filtro=filtro), valores)
        parcelas = [fila_publica(fila) for fila in cursor.fetchall()]
    return respuesta(200, {"total": len(parcelas), "parcelas": parcelas})


@endpoint()
def lambda_handler(evento, contexto, sesion):
    if "id" in (evento.get("pathParameters") or {}):
        return _una(evento, sesion)
    return _lista(sesion)
