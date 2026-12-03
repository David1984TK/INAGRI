"""PUT /parcelas/{id}: modifica los datos de una parcela y, si se manda, su ciclo de siembra.

Se puede mandar cualquiera de estos campos: id_productor, nombre, ubicacion, superficie_ha
y ciclo: {id_cultivo, fecha_siembra, fecha_cosecha_estimada?, estado?}. El ciclo actualiza el
planeado o en curso de la parcela, o crea uno si no tiene.
- El administrador puede modificar cualquier parcela y cambiarla de productor.
- Un productor solo sus parcelas, y no las puede pasar a otro productor.
Si la parcela no existe (o no es del productor) responde 404.
Si se cambia id_productor y ese productor no existe, o el cultivo no existe, responde 404.
"""
from psycopg2 import errors

from common.api import ErrorHttp, SolicitudInvalida, endpoint, exigir, id_de_ruta
from common.catalogo import (
    COLUMNAS_PARCELA,
    fila_publica,
    guardar_ciclo,
    separar_ciclo,
    sql_actualizar,
    validar_parcela,
)
from common.rds import obtener_conexion, transaccion
from common.respuestas import error, respuesta
from common.validaciones import leer_cuerpo

ERRORES = {errors.ForeignKeyViolation: (404, "No existe un productor con ese id_productor.")}
NO_EXISTE = "No existe una parcela con ese id."


@endpoint()
def lambda_handler(evento, contexto, sesion):
    id_parcela = id_de_ruta(evento, "de la parcela")
    datos, ciclo, problema = separar_ciclo(leer_cuerpo(evento))
    if problema:
        raise SolicitudInvalida(problema)
    # Con ciclo se puede mandar solo el ciclo; sin ciclo hace falta al menos un campo de la parcela.
    cambios = exigir(validar_parcela(datos, parcial=True)) if datos or ciclo is None else {}
    if "id_productor" in cambios:
        sesion.exigir_dueno(cambios["id_productor"])

    # El productor solo actualiza filas suyas: la condición va en la misma consulta.
    condiciones = {"id_parcela": id_parcela}
    if not sesion.es_admin:
        condiciones["id_productor"] = sesion.id_productor

    with transaccion(obtener_conexion, "No se pudo actualizar la parcela.", ERRORES) as cursor:
        if cambios:
            cursor.execute(*sql_actualizar("parcelas", cambios, condiciones, COLUMNAS_PARCELA))
        else:
            filtro = " AND ".join(f"{c} = %s" for c in condiciones)
            cursor.execute(f"SELECT {COLUMNAS_PARCELA} FROM parcelas WHERE {filtro}", list(condiciones.values()))
        fila = cursor.fetchone()
        if fila is None:
            return error(404, NO_EXISTE)
        parcela = fila_publica(fila)
        if ciclo is not None:
            guardado = guardar_ciclo(cursor, id_parcela, ciclo)
            if guardado is None:
                raise ErrorHttp(404, "No existe un cultivo con ese id_cultivo.")
            parcela["ciclo"] = fila_publica(guardado)

    return respuesta(200, {"mensaje": "Parcela actualizada", "parcela": parcela})
