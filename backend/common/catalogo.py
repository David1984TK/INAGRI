"""Validaciones y utilidades compartidas por las Lambdas del catálogo (RDS)."""
import re
from datetime import date, datetime
from decimal import Decimal

from common.fechas import formatear_fecha
from common.validaciones import a_decimal, entero_positivo

ESTATUS = ("activo", "inactivo")
PATRON_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PATRON_TELEFONO = re.compile(r"^[0-9+\- ]{7,20}$")
SUPERFICIE_MAX = Decimal("10000")


def leer_id(evento, nombre="id"):
    """Saca un id numérico de la ruta. Regresa el entero o None si no es válido."""
    valor = str((evento.get("pathParameters") or {}).get(nombre, ""))
    if valor.isdigit() and int(valor) > 0:
        return int(valor)
    return None


def fila_publica(fila):
    """Convierte las fechas a texto ISO 8601 para poder mandarlas en JSON."""
    resultado = {}
    for campo, valor in dict(fila).items():
        if isinstance(valor, datetime):
            valor = formatear_fecha(valor)
        elif isinstance(valor, date):
            valor = valor.isoformat()
        resultado[campo] = valor
    return resultado


# Cada validador regresa (valor_limpio, None) o (None, mensaje).

def validar_texto(campo, maximo):
    def validador(valor):
        if not isinstance(valor, str) or not 0 < len(valor.strip()) <= maximo:
            return None, f"{campo} debe ser un texto de 1 a {maximo} caracteres."
        return valor.strip(), None

    return validador


def validar_opcional(validador):
    """Permite mandar null para dejar el campo vacío."""

    def envoltura(valor):
        if valor is None:
            return None, None
        return validador(valor)

    return envoltura


def validar_telefono(valor):
    if not isinstance(valor, str) or not PATRON_TELEFONO.match(valor.strip()):
        return None, "telefono debe tener de 7 a 20 caracteres (números, espacios, + o -)."
    return valor.strip(), None


def validar_correo(valor):
    if not isinstance(valor, str) or len(valor) > 100 or not PATRON_CORREO.match(valor.strip()):
        return None, "correo no tiene un formato válido."
    return valor.strip().lower(), None


def validar_estatus(valor):
    if valor not in ESTATUS:
        return None, "estatus debe ser 'activo' o 'inactivo'."
    return valor, None


def validar_id_productor(valor):
    if not entero_positivo(valor):
        return None, "id_productor debe ser un número entero positivo."
    return valor, None


def validar_superficie(valor):
    numero = a_decimal(valor)
    if numero is None or not Decimal("0") < numero <= SUPERFICIE_MAX:
        return None, f"superficie_ha debe ser un número mayor a 0 y hasta {SUPERFICIE_MAX}."
    return numero.quantize(Decimal("0.01")), None


def validar_campos(datos, campos, obligatorios, parcial):
    """Valida un cuerpo contra un diccionario {campo: validador}.

    parcial=False (POST): exige los obligatorios.
    parcial=True  (PUT):  basta con mandar al menos un campo.
    Regresa (valores, None) o (None, mensaje).
    """
    no_permitidos = sorted(set(datos) - set(campos))
    if no_permitidos:
        return None, "Campos no permitidos: " + ", ".join(no_permitidos) + "."

    if not parcial:
        for campo in obligatorios:
            if datos.get(campo) is None:
                return None, f"Falta el campo obligatorio: {campo}."

    valores = {}
    for campo, validador in campos.items():
        if campo in datos:
            if campo in obligatorios and datos[campo] is None:
                return None, f"{campo} no puede quedar vacío."
            valor, problema = validador(datos[campo])
            if problema:
                return None, problema
            valores[campo] = valor

    if parcial and not valores:
        return None, "Manda al menos uno de estos campos: " + ", ".join(campos) + "."
    return valores, None


# El correo es obligatorio porque es con el que el productor inicia sesión.
CAMPOS_PRODUCTOR = {
    "nombre": validar_texto("nombre", 100),
    "correo": validar_correo,
    "telefono": validar_opcional(validar_telefono),
    "comunidad": validar_opcional(validar_texto("comunidad", 100)),
    "estatus": validar_estatus,
}
OBLIGATORIOS_PRODUCTOR = ("nombre", "correo")

CAMPOS_PARCELA = {
    "id_productor": validar_id_productor,
    "nombre": validar_texto("nombre", 100),
    "ubicacion": validar_opcional(validar_texto("ubicacion", 150)),
    "superficie_ha": validar_superficie,
}
OBLIGATORIOS_PARCELA = ("id_productor", "nombre", "superficie_ha")


def validar_productor(datos, parcial=False):
    return validar_campos(datos, CAMPOS_PRODUCTOR, OBLIGATORIOS_PRODUCTOR, parcial)


def validar_parcela(datos, parcial=False):
    return validar_campos(datos, CAMPOS_PARCELA, OBLIGATORIOS_PARCELA, parcial)


# ---------- SQL dinámico (los nombres de columna vienen de CAMPOS_*, nunca del usuario) ----------

COLUMNAS_PRODUCTOR = "id_productor, nombre, telefono, correo, comunidad, estatus, fecha_alta"
COLUMNAS_PARCELA = "id_parcela, id_productor, nombre, ubicacion, superficie_ha, fecha_alta"


def sql_insertar(tabla, valores, retorno):
    """Regresa (sql, parametros) de un INSERT ... RETURNING con las columnas de valores."""
    columnas = list(valores)
    sql = (
        f"INSERT INTO {tabla} ({', '.join(columnas)}) "
        f"VALUES ({', '.join(['%s'] * len(columnas))}) RETURNING {retorno}"
    )
    return sql, [valores[c] for c in columnas]


def sql_actualizar(tabla, cambios, condiciones, retorno=None):
    """Regresa (sql, parametros) de un UPDATE ... WHERE c1 = %s AND c2 = %s [RETURNING ...]."""
    asignaciones = ", ".join(f"{c} = %s" for c in cambios)
    filtro = " AND ".join(f"{c} = %s" for c in condiciones)
    sql = f"UPDATE {tabla} SET {asignaciones} WHERE {filtro}"
    if retorno:
        sql += f" RETURNING {retorno}"
    return sql, list(cambios.values()) + list(condiciones.values())


# ---------- Ciclo de siembra (se manda junto con la parcela en POST y PUT /parcelas) ----------

ESTADOS_CICLO = ("planeado", "en_curso", "cosechado", "cancelado")
# El ciclo "actual" de una parcela es el planeado o en curso más reciente.
ESTADOS_CICLO_ACTUAL = ("planeado", "en_curso")


def _fecha(valor):
    if not isinstance(valor, str):
        return None
    try:
        return date.fromisoformat(valor.strip())
    except ValueError:
        return None


def validar_ciclo(valor):
    """Valida {id_cultivo, fecha_siembra, fecha_cosecha_estimada?, estado?}.

    Regresa (ciclo_limpio, None) o (None, mensaje). Las fechas van como AAAA-MM-DD.
    """
    if not isinstance(valor, dict):
        return None, "ciclo debe ser un objeto con id_cultivo y fecha_siembra."
    no_permitidos = sorted(set(valor) - {"id_cultivo", "fecha_siembra", "fecha_cosecha_estimada", "estado"})
    if no_permitidos:
        return None, "Campos no permitidos en ciclo: " + ", ".join(no_permitidos) + "."
    if not entero_positivo(valor.get("id_cultivo")):
        return None, "ciclo.id_cultivo debe ser un número entero positivo."
    siembra = _fecha(valor.get("fecha_siembra"))
    if siembra is None:
        return None, "ciclo.fecha_siembra debe tener formato AAAA-MM-DD."
    cosecha = None
    if valor.get("fecha_cosecha_estimada") is not None:
        cosecha = _fecha(valor["fecha_cosecha_estimada"])
        if cosecha is None:
            return None, "ciclo.fecha_cosecha_estimada debe tener formato AAAA-MM-DD."
        if cosecha <= siembra:
            return None, "La cosecha estimada debe ser después de la siembra."
    estado = valor.get("estado", "en_curso")
    if estado not in ESTADOS_CICLO:
        return None, "ciclo.estado debe ser planeado, en_curso, cosechado o cancelado."
    return {
        "id_cultivo": valor["id_cultivo"],
        "fecha_siembra": siembra,
        "fecha_cosecha_estimada": cosecha,
        "estado": estado,
    }, None


def separar_ciclo(datos):
    """Saca "ciclo" del cuerpo de una parcela. Regresa (datos_sin_ciclo, ciclo_o_None, problema)."""
    datos = dict(datos)
    if "ciclo" not in datos or datos["ciclo"] is None:
        datos.pop("ciclo", None)
        return datos, None, None
    ciclo, problema = validar_ciclo(datos.pop("ciclo"))
    return datos, ciclo, problema


SQL_CULTIVO_EXISTE = "SELECT 1 FROM cultivos WHERE id_cultivo = %s"
SQL_CICLO_ACTUAL = """
    SELECT id_ciclo FROM ciclos_siembra
    WHERE id_parcela = %s AND estado IN ('planeado', 'en_curso')
    ORDER BY fecha_siembra DESC, id_ciclo DESC
    LIMIT 1
"""
COLUMNAS_CICLO = "id_ciclo, id_cultivo, fecha_siembra, fecha_cosecha_estimada, estado"


def guardar_ciclo(cursor, id_parcela, ciclo):
    """Guarda el ciclo actual de la parcela: actualiza el planeado/en curso o crea uno nuevo.

    Se usa dentro de la misma transacción que la parcela. Regresa la fila guardada,
    o None si el cultivo no existe (la Lambda responde 404).
    """
    cursor.execute(SQL_CULTIVO_EXISTE, [ciclo["id_cultivo"]])
    if cursor.fetchone() is None:
        return None
    cursor.execute(SQL_CICLO_ACTUAL, [id_parcela])
    actual = cursor.fetchone()
    if actual is None:
        sql, parametros = sql_insertar("ciclos_siembra", {"id_parcela": id_parcela, **ciclo}, COLUMNAS_CICLO)
    else:
        sql, parametros = sql_actualizar(
            "ciclos_siembra", ciclo, {"id_ciclo": actual["id_ciclo"]}, COLUMNAS_CICLO
        )
    cursor.execute(sql, parametros)
    return cursor.fetchone()
