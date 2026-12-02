"""GET /productores y GET /productores/{id}: consulta productores en RDS.

- /productores          lista todos (solo el administrador). Filtro opcional: ?estatus=activo o ?estatus=inactivo
- /productores/{id}     regresa uno, con el total de parcelas. 404 si no existe.
                        El administrador puede ver cualquiera; un productor, solo el suyo.
"""
from common.api import ErrorHttp, SIN_PERMISO, SolicitudInvalida, endpoint, id_de_ruta
from common.catalogo import ESTATUS, fila_publica
from common.rds import obtener_conexion, transaccion
from common.respuestas import error, respuesta

SQL_BASE = """
    SELECT pr.id_productor, pr.nombre, pr.telefono, pr.correo, pr.comunidad, pr.estatus, pr.fecha_alta,
           COUNT(pa.id_parcela) AS total_parcelas
    FROM productores pr
    LEFT JOIN parcelas pa ON pa.id_productor = pr.id_productor
"""
SQL_AGRUPAR = " GROUP BY pr.id_productor ORDER BY pr.id_productor"


def _consulta(evento, sesion):
    """Regresa (sql, valores, id_productor o None si es la lista)."""
    if "id" in (evento.get("pathParameters") or {}):
        id_productor = id_de_ruta(evento, "del productor")
        sesion.exigir_dueno(id_productor)
        return SQL_BASE + " WHERE pr.id_productor = %s" + SQL_AGRUPAR, [id_productor], id_productor

    if not sesion.es_admin:
        raise ErrorHttp(403, SIN_PERMISO)
    estatus = (evento.get("queryStringParameters") or {}).get("estatus")
    if estatus is None:
        return SQL_BASE + SQL_AGRUPAR, [], None
    if estatus not in ESTATUS:
        raise SolicitudInvalida("estatus debe ser 'activo' o 'inactivo'.")
    return SQL_BASE + " WHERE pr.estatus = %s" + SQL_AGRUPAR, [estatus], None


@endpoint()
def lambda_handler(evento, contexto, sesion):
    sql, valores, id_productor = _consulta(evento, sesion)

    with transaccion(obtener_conexion, "No se pudieron consultar los productores.") as cursor:
        cursor.execute(sql, valores)
        productores = [fila_publica(fila) for fila in cursor.fetchall()]

    if id_productor is None:
        return respuesta(200, {"total": len(productores), "productores": productores})
    if not productores:
        return error(404, "No existe un productor con ese id.")
    return respuesta(200, {"productor": productores[0]})
