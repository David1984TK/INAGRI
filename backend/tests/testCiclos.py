"""Catálogo de cultivos, ciclo de siembra en POST/PUT /parcelas y DELETE con ciclos."""
import json
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from psycopg2 import errors

from lambdas.catalogo import actualizarParcela, crearParcela, eliminarParcela, obtenerCultivos
from tests.conexionFalsa import ConexionFalsa
from tests.sesiones import admin, productor

FECHA = datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc)
PARCELA = {"id_parcela": 11, "id_productor": 1, "nombre": "Los Nogales", "ubicacion": None,
           "superficie_ha": Decimal("4.75"), "fecha_alta": FECHA}
CICLO_GUARDADO = {"id_ciclo": 30, "id_cultivo": 2, "fecha_siembra": date(2026, 12, 1),
                  "fecha_cosecha_estimada": date(2027, 3, 1), "estado": "en_curso"}
CICLO = {"id_cultivo": 2, "fecha_siembra": "2026-12-01", "fecha_cosecha_estimada": "2027-03-01",
         "estado": "en_curso"}


def _usar(monkeypatch, modulo, conexion):
    monkeypatch.setattr(modulo, "obtener_conexion", lambda: conexion)
    return conexion


def _evento(cuerpo=None, id_ruta=None, sesion=None):
    evento = {"headers": sesion or admin()}
    if cuerpo is not None:
        evento["body"] = json.dumps(cuerpo)
    if id_ruta is not None:
        evento["pathParameters"] = {"id": str(id_ruta)}
    return evento


# ---------- GET /cultivos ----------

def test_lista_los_cultivos(monkeypatch):
    fila = {"id_cultivo": 2, "nombre": "Frijol", "tipo": "Leguminosa", "duracion_dias": 90,
            "humedad_min": Decimal("40"), "humedad_max": Decimal("65"),
            "temp_min": Decimal("15"), "temp_max": Decimal("28")}
    _usar(monkeypatch, obtenerCultivos, ConexionFalsa([fila]))
    resp = obtenerCultivos.lambda_handler(_evento(sesion=productor()), None)
    cuerpo = json.loads(resp["body"])
    assert resp["statusCode"] == 200
    assert cuerpo["total"] == 1 and cuerpo["cultivos"][0]["duracion_dias"] == 90
    assert cuerpo["cultivos"][0]["humedad_min"] == 40


def test_cultivos_pide_sesion(monkeypatch):
    _usar(monkeypatch, obtenerCultivos, ConexionFalsa())
    assert obtenerCultivos.lambda_handler({"headers": {}}, None)["statusCode"] == 401


# ---------- POST /parcelas con ciclo ----------

def test_crea_parcela_con_ciclo_en_la_misma_transaccion(monkeypatch):
    # INSERT parcela, existe cultivo, no hay ciclo actual, INSERT ciclo
    conexion = _usar(monkeypatch, crearParcela,
                     ConexionFalsa([PARCELA], [{"?column?": 1}], [], [CICLO_GUARDADO]))
    cuerpo = {"nombre": "Los Nogales", "superficie_ha": 4.75, "ciclo": CICLO}
    resp = crearParcela.lambda_handler(_evento(cuerpo, sesion=productor()), None)
    datos = json.loads(resp["body"])["parcela"]

    assert resp["statusCode"] == 201
    assert datos["ciclo"]["fecha_siembra"] == "2026-12-01" and datos["ciclo"]["estado"] == "en_curso"
    sql_ciclo, valores = conexion.consultas[3]
    assert sql_ciclo.startswith("INSERT INTO ciclos_siembra")
    assert valores[0] == 11 and valores[1] == 2
    assert conexion.confirmada


def test_cultivo_inexistente_deshace_la_parcela(monkeypatch):
    conexion = _usar(monkeypatch, crearParcela, ConexionFalsa([PARCELA], []))
    cuerpo = {"nombre": "X", "superficie_ha": 1, "ciclo": {**CICLO, "id_cultivo": 99}}
    resp = crearParcela.lambda_handler(_evento(cuerpo, sesion=productor()), None)
    assert resp["statusCode"] == 404
    assert "cultivo" in json.loads(resp["body"])["error"]
    assert conexion.revertida and not conexion.confirmada


@pytest.mark.parametrize(
    "ciclo, mensaje",
    [
        ({"fecha_siembra": "2026-12-01"}, "id_cultivo"),
        ({"id_cultivo": 2, "fecha_siembra": "01/12/2026"}, "AAAA-MM-DD"),
        ({**CICLO, "fecha_cosecha_estimada": "2026-11-01"}, "después de la siembra"),
        ({**CICLO, "estado": "sembrado"}, "planeado"),
        ({**CICLO, "id_parcela": 3}, "no permitidos"),
        ("maiz", "objeto"),
    ],
)
def test_ciclo_invalido_regresa_400(monkeypatch, ciclo, mensaje):
    conexion = _usar(monkeypatch, crearParcela, ConexionFalsa())
    resp = crearParcela.lambda_handler(_evento({"nombre": "X", "superficie_ha": 1, "ciclo": ciclo}), None)
    assert resp["statusCode"] == 400
    assert mensaje in json.loads(resp["body"])["error"]
    assert conexion.consultas == []


def test_ciclo_null_no_crea_ciclo(monkeypatch):
    conexion = _usar(monkeypatch, crearParcela, ConexionFalsa([PARCELA]))
    cuerpo = {"id_productor": 1, "nombre": "X", "superficie_ha": 1, "ciclo": None}
    assert crearParcela.lambda_handler(_evento(cuerpo), None)["statusCode"] == 201
    assert len(conexion.consultas) == 1


# ---------- PUT /parcelas/{id} con ciclo ----------

def test_actualiza_el_ciclo_actual_si_existe(monkeypatch):
    conexion = _usar(monkeypatch, actualizarParcela,
                     ConexionFalsa([PARCELA], [{"?column?": 1}], [{"id_ciclo": 30}], [CICLO_GUARDADO]))
    cuerpo = {"nombre": "Los Nogales", "ciclo": CICLO}
    resp = actualizarParcela.lambda_handler(_evento(cuerpo, id_ruta=11, sesion=productor()), None)
    assert resp["statusCode"] == 200
    sql, valores = conexion.consultas[3]
    assert sql.startswith("UPDATE ciclos_siembra") and valores[-1] == 30


def test_puede_mandar_solo_el_ciclo(monkeypatch):
    conexion = _usar(monkeypatch, actualizarParcela,
                     ConexionFalsa([PARCELA], [{"?column?": 1}], [], [CICLO_GUARDADO]))
    resp = actualizarParcela.lambda_handler(_evento({"ciclo": CICLO}, id_ruta=11, sesion=productor()), None)
    assert resp["statusCode"] == 200
    sql, valores = conexion.consultas[0]
    assert sql.startswith("SELECT") and "id_productor = %s" in sql and valores == [11, 1]


def test_no_toca_ciclos_de_parcelas_ajenas(monkeypatch):
    conexion = _usar(monkeypatch, actualizarParcela, ConexionFalsa([]))
    resp = actualizarParcela.lambda_handler(_evento({"ciclo": CICLO}, id_ruta=11, sesion=productor()), None)
    assert resp["statusCode"] == 404
    assert len(conexion.consultas) == 1


def test_sin_campos_ni_ciclo_regresa_400(monkeypatch):
    _usar(monkeypatch, actualizarParcela, ConexionFalsa())
    assert actualizarParcela.lambda_handler(_evento({}, id_ruta=11), None)["statusCode"] == 400


# ---------- DELETE /parcelas/{id} ----------

def test_elimina_la_parcela_y_sus_ciclos(monkeypatch):
    conexion = _usar(monkeypatch, eliminarParcela, ConexionFalsa([{"id_parcela": 11}], [], []))
    resp = eliminarParcela.lambda_handler(_evento(id_ruta=11, sesion=productor()), None)
    assert resp["statusCode"] == 200
    sqls = [sql for sql, _ in conexion.consultas]
    assert "FOR UPDATE" in sqls[0] and "id_productor = %s" in sqls[0]
    assert sqls[1].startswith("DELETE FROM ciclos_siembra")
    assert sqls[2].startswith("DELETE FROM parcelas")


def test_con_sensores_responde_409_y_deshace_todo(monkeypatch):
    conexion = _usar(
        monkeypatch, eliminarParcela,
        ConexionFalsa([{"id_parcela": 1}], [], error=errors.ForeignKeyViolation("fk"), error_en=3),
    )
    resp = eliminarParcela.lambda_handler(_evento(id_ruta=1), None)
    assert resp["statusCode"] == 409
    assert "sensores" in json.loads(resp["body"])["error"]
    assert conexion.revertida
