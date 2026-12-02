"""PUT /productores/{id}: modifica los datos de un productor.

- El administrador puede cambiar cualquier campo: nombre, correo, telefono, comunidad, estatus.
  Para dar de baja sin borrar, mandar {"estatus": "inactivo"}: ya no podrá iniciar sesión.
- Un productor solo puede cambiar SUS datos personales, y no su estatus.
Si cambia el nombre o el correo, también se actualiza su cuenta de acceso (usuarios).
"""
from psycopg2 import errors

from common.api import ErrorHttp, SIN_PERMISO, endpoint, exigir, id_de_ruta
from common.catalogo import COLUMNAS_PRODUCTOR, fila_publica, sql_actualizar, validar_productor
from common.rds import obtener_conexion, transaccion
from common.respuestas import error, respuesta
from common.validaciones import leer_cuerpo

CAMPOS_DE_LA_CUENTA = ("nombre", "correo")
ERRORES = {errors.UniqueViolation: (409, "Ya existe una cuenta con ese correo.")}


@endpoint()
def lambda_handler(evento, contexto, sesion):
    id_productor = id_de_ruta(evento, "del productor")
    sesion.exigir_dueno(id_productor)
    cambios = exigir(validar_productor(leer_cuerpo(evento), parcial=True))
    if "estatus" in cambios and not sesion.es_admin:
        raise ErrorHttp(403, SIN_PERMISO)

    sql, parametros = sql_actualizar(
        "productores", cambios, {"id_productor": id_productor}, COLUMNAS_PRODUCTOR
    )
    cambios_cuenta = {c: v for c, v in cambios.items() if c in CAMPOS_DE_LA_CUENTA}

    with transaccion(obtener_conexion, "No se pudo actualizar el productor.", ERRORES) as cursor:
        cursor.execute(sql, parametros)
        fila = cursor.fetchone()
        if fila is not None and cambios_cuenta:
            cursor.execute(*sql_actualizar("usuarios", cambios_cuenta, {"id_productor": id_productor}))

    if fila is None:
        return error(404, "No existe un productor con ese id.")
    return respuesta(200, {"mensaje": "Productor actualizado", "productor": fila_publica(fila)})
