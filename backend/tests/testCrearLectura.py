import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from botocore.exceptions import ClientError

from psycopg2 import OperationalError

from lambdas.lecturas import crearLectura
from tests.conexionFalsa import ConexionFalsa
from tests.sesiones import admin, productor  # noqa: F401

LLAVE_SENSORES = "llave-de-sensores-solo-para-pytest-0123456789"


class TablaFalsa:
    """Imita la tabla de DynamoDB sin conectarse a AWS."""

    def __init__(self, error=None):
        self.items = []
        self.error = error

    def put_item(self, Item, ConditionExpression=None):
        if self.error:
            raise self.error
        self.items.append(Item)


def _evento_base(cuerpo):
    return {"body": json.dumps(cuerpo)}


def _evento(*args, sesion=None, **kwargs):
    """Evento con sesión de administrador, salvo que se indique otra (sesion=productor(...))."""
    evento = _evento_base(*args, **kwargs)
    evento["headers"] = admin() if sesion is None else sesion
    return evento


def _cuerpo_valido(**cambios):
    cuerpo = {"id_sensor": 1, "humedad": 42.5, "temperatura": 27}
    cuerpo.update(cambios)
    return cuerpo


@pytest.fixture
def tabla(monkeypatch):
    falsa = TablaFalsa()
    monkeypatch.setattr(crearLectura, "obtener_tabla", lambda: falsa)
    return falsa


def _usar_rds(monkeypatch, *resultados, **opciones):
    """Simula RDS: cada llamada a obtener_conexion regresa una conexión nueva con esas filas."""
    conexiones = []

    def conectar():
        conexiones.append(ConexionFalsa(*resultados, **opciones))
        return conexiones[-1]

    monkeypatch.setattr(crearLectura, "obtener_conexion", conectar)
    return conexiones


@pytest.fixture(autouse=True)
def rds(monkeypatch):
    """Por defecto el sensor existe y es del productor 1."""
    return _usar_rds(monkeypatch, [{"id_productor": 1}])


def test_guarda_una_lectura_valida(tabla):
    resp = crearLectura.lambda_handler(_evento(_cuerpo_valido()), None)

    assert resp["statusCode"] == 201
    assert len(tabla.items) == 1
    item = tabla.items[0]
    assert item["id_sensor"] == 1
    assert item["humedad"] == Decimal("42.5")
    assert item["temperatura"] == Decimal("27")
    assert item["origen"] == "manual"  # la registró un usuario con sesión
    assert item["id_usuario"] == 1
    assert isinstance(item["expira_en"], int)


def test_sin_fecha_usa_la_hora_actual(tabla):
    antes = datetime.now(timezone.utc).replace(microsecond=0)
    crearLectura.lambda_handler(_evento(_cuerpo_valido()), None)
    guardada = datetime.strptime(tabla.items[0]["fecha_hora"], "%Y-%m-%dT%H:%M:%SZ")
    assert abs(guardada.replace(tzinfo=timezone.utc) - antes) < timedelta(seconds=5)


def test_normaliza_la_fecha_a_utc(tabla):
    cuerpo = _cuerpo_valido(fecha_hora="2026-11-09T16:00:00-06:00")
    crearLectura.lambda_handler(_evento(cuerpo), None)
    assert tabla.items[0]["fecha_hora"] == "2026-11-09T22:00:00Z"


def test_expira_en_suma_los_dias_de_retencion(tabla):
    cuerpo = _cuerpo_valido(fecha_hora="2026-11-09T22:00:00Z")
    crearLectura.lambda_handler(_evento(cuerpo), None)
    esperado = datetime(2026, 11, 9, 22, 0, tzinfo=timezone.utc) + timedelta(
        days=crearLectura.DIAS_RETENCION
    )
    assert tabla.items[0]["expira_en"] == int(esperado.timestamp())


def test_guarda_los_campos_opcionales(tabla):
    cuerpo = _cuerpo_valido(origen="manual", registrado_por=" jperez ", id_parcela=3)
    crearLectura.lambda_handler(_evento(cuerpo), None)
    item = tabla.items[0]
    assert item["origen"] == "manual"
    assert item["registrado_por"] == "jperez"
    assert item["id_parcela"] == 3


@pytest.mark.parametrize("campo", ["id_sensor", "humedad", "temperatura"])
def test_falta_un_campo_obligatorio(tabla, campo):
    cuerpo = _cuerpo_valido()
    del cuerpo[campo]
    resp = crearLectura.lambda_handler(_evento(cuerpo), None)
    assert resp["statusCode"] == 400
    assert campo in json.loads(resp["body"])["error"]
    assert tabla.items == []


@pytest.mark.parametrize(
    "cambios",
    [
        {"humedad": 101},
        {"humedad": -1},
        {"humedad": "mucha"},
        {"temperatura": 90},
        {"temperatura": None},
        {"id_sensor": 0},
        {"id_sensor": "1"},
        {"id_sensor": True},
        {"origen": "satelite"},
        {"fecha_hora": "ayer"},
        {"fecha_hora": "2999-01-01T00:00:00Z"},
        {"id_parcela": -5},
        {"registrado_por": ""},
    ],
)
def test_rechaza_datos_invalidos(tabla, cambios):
    resp = crearLectura.lambda_handler(_evento(_cuerpo_valido(**cambios)), None)
    assert resp["statusCode"] == 400
    assert tabla.items == []


@pytest.mark.parametrize("evento", [{}, {"body": "esto no es json"}, {"body": "[1, 2]"}])
def test_cuerpo_invalido(tabla, evento):
    resp = crearLectura.lambda_handler({**evento, "headers": admin()}, None)
    assert resp["statusCode"] == 400


def test_lectura_duplicada_regresa_409(monkeypatch):
    duplicado = ClientError(
        {"Error": {"Code": "ConditionalCheckFailedException", "Message": "duplicada"}},
        "PutItem",
    )
    monkeypatch.setattr(crearLectura, "obtener_tabla", lambda: TablaFalsa(duplicado))
    resp = crearLectura.lambda_handler(_evento(_cuerpo_valido()), None)
    assert resp["statusCode"] == 409


def test_error_de_dynamodb_regresa_500(monkeypatch):
    fallo = ClientError({"Error": {"Code": "InternalServerError", "Message": "x"}}, "PutItem")
    monkeypatch.setattr(crearLectura, "obtener_tabla", lambda: TablaFalsa(fallo))
    resp = crearLectura.lambda_handler(_evento(_cuerpo_valido()), None)
    assert resp["statusCode"] == 500


# ---------- El sensor debe existir en RDS ----------

def test_consulta_en_rds_el_sensor_de_la_lectura(tabla, rds):
    crearLectura.lambda_handler(_evento(_cuerpo_valido(id_sensor=7)), None)
    sql, valores = rds[0].consultas[0]
    assert "FROM sensores" in sql
    assert valores == [7]


def test_sensor_inexistente_regresa_404(monkeypatch, tabla):
    _usar_rds(monkeypatch, [])
    resp = crearLectura.lambda_handler(_evento(_cuerpo_valido(id_sensor=99)), None)
    assert resp["statusCode"] == 404
    assert json.loads(resp["body"])["error"] == "El sensor no existe."
    assert tabla.items == []


def test_sensor_con_llave_e_inexistente_regresa_404(monkeypatch, tabla):
    monkeypatch.setenv("SENSOR_API_KEY", LLAVE_SENSORES)
    _usar_rds(monkeypatch, [])
    evento = _evento_base(_cuerpo_valido(id_sensor=99))
    evento["headers"] = {"x-api-key": LLAVE_SENSORES}
    resp = crearLectura.lambda_handler(evento, None)
    assert resp["statusCode"] == 404
    assert tabla.items == []


def test_sensor_con_llave_registra_en_sensor_de_cualquier_productor(monkeypatch, tabla):
    monkeypatch.setenv("SENSOR_API_KEY", LLAVE_SENSORES)
    _usar_rds(monkeypatch, [{"id_productor": 5}])
    evento = _evento_base(_cuerpo_valido())
    evento["headers"] = {"x-api-key": LLAVE_SENSORES}
    resp = crearLectura.lambda_handler(evento, None)
    assert resp["statusCode"] == 201
    assert tabla.items[0]["origen"] == "sensor"


def test_productor_no_registra_lecturas_en_sensor_ajeno(monkeypatch, tabla):
    _usar_rds(monkeypatch, [{"id_productor": 2}])
    resp = crearLectura.lambda_handler(_evento(_cuerpo_valido(), sesion=productor(id_productor=1)), None)
    assert resp["statusCode"] == 403
    assert tabla.items == []


def test_productor_registra_lecturas_en_su_sensor(tabla):
    resp = crearLectura.lambda_handler(_evento(_cuerpo_valido(), sesion=productor(id_productor=1)), None)
    assert resp["statusCode"] == 201
    assert tabla.items[0]["origen"] == "manual"
    assert tabla.items[0]["id_usuario"] == 2


def test_administrador_registra_lecturas_en_cualquier_sensor(monkeypatch, tabla):
    _usar_rds(monkeypatch, [{"id_productor": 5}])
    resp = crearLectura.lambda_handler(_evento(_cuerpo_valido()), None)
    assert resp["statusCode"] == 201


def test_datos_invalidos_no_consultan_rds(tabla, rds):
    resp = crearLectura.lambda_handler(_evento(_cuerpo_valido(humedad=101)), None)
    assert resp["statusCode"] == 400
    assert rds == []


def test_error_de_rds_regresa_500_y_no_guarda(monkeypatch, tabla):
    _usar_rds(monkeypatch, error=OperationalError("sin conexión"))
    resp = crearLectura.lambda_handler(_evento(_cuerpo_valido()), None)
    assert resp["statusCode"] == 500
    assert "sin conexión" not in resp["body"]
    assert tabla.items == []
