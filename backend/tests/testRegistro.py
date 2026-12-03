"""POST /auth/registro: crear cuenta de productor desde el login."""
import json
from datetime import datetime, timezone

import pytest
from psycopg2 import OperationalError, errors

from common.seguridad import verificar_contrasena, verificar_token
from lambdas.auth import registrarCuenta
from tests.conexionFalsa import ConexionFalsa

FECHA = datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc)
PRODUCTOR = {
    "id_productor": 7, "nombre": "Ana Vega", "telefono": None, "correo": "ana@ejemplo.com",
    "comunidad": None, "estatus": "activo", "fecha_alta": FECHA,
}
USUARIO = {
    "id_usuario": 9, "nombre": "Ana Vega", "correo": "ana@ejemplo.com", "rol": "productor",
    "id_productor": 7, "debe_cambiar_contrasena": False,
}


def _usar(monkeypatch, conexion):
    monkeypatch.setattr(registrarCuenta, "obtener_conexion", lambda: conexion)
    return conexion


def _registro(**cambios):
    cuerpo = {"nombre": "Ana Vega", "correo": "  ANA@ejemplo.com ", "contrasena": "Cosecha2026"}
    cuerpo.update(cambios)
    return {"body": json.dumps(cuerpo)}


def test_crea_productor_y_cuenta_y_regresa_sesion(monkeypatch):
    conexion = _usar(monkeypatch, ConexionFalsa([PRODUCTOR], [USUARIO]))
    resp = registrarCuenta.lambda_handler(_registro(), None)
    cuerpo = json.loads(resp["body"])

    assert resp["statusCode"] == 201
    assert cuerpo["usuario"] == USUARIO
    datos = verificar_token(cuerpo["token"])
    assert (datos["sub"], datos["rol"], datos["id_productor"], datos["cambiar"]) == ("9", "productor", 7, False)

    sql_productor, valores_productor = conexion.consultas[0]
    assert sql_productor.startswith("INSERT INTO productores")
    assert "ana@ejemplo.com" in valores_productor  # correo limpio y en minúsculas
    sql_usuario, valores_usuario = conexion.consultas[1]
    assert "'productor'" in sql_usuario and "FALSE" in sql_usuario
    assert verificar_contrasena("Cosecha2026", valores_usuario[2])
    assert valores_usuario[3] == 7
    assert conexion.confirmada


def test_no_regresa_el_hash_ni_la_contrasena(monkeypatch):
    _usar(monkeypatch, ConexionFalsa([PRODUCTOR], [USUARIO]))
    cuerpo = registrarCuenta.lambda_handler(_registro(), None)["body"]
    assert "Cosecha2026" not in cuerpo and "scrypt" not in cuerpo


def test_campos_opcionales(monkeypatch):
    conexion = _usar(monkeypatch, ConexionFalsa([PRODUCTOR], [USUARIO]))
    resp = registrarCuenta.lambda_handler(_registro(telefono="777 123 4567", comunidad="Cuautla"), None)
    assert resp["statusCode"] == 201
    assert "777 123 4567" in conexion.consultas[0][1] and "Cuautla" in conexion.consultas[0][1]


def test_correo_repetido_regresa_409(monkeypatch):
    conexion = _usar(monkeypatch, ConexionFalsa(error=errors.UniqueViolation("duplicado")))
    resp = registrarCuenta.lambda_handler(_registro(), None)
    assert resp["statusCode"] == 409
    assert json.loads(resp["body"])["error"] == "Ya existe una cuenta con ese correo."
    assert conexion.revertida


@pytest.mark.parametrize(
    "cambios, mensaje",
    [
        ({"contrasena": "corta1"}, "de 8 a 72 caracteres"),
        ({"contrasena": "sinnumeros"}, "una letra y un número"),
        ({"contrasena": None}, "de 8 a 72 caracteres"),
        ({"correo": "no-es-correo"}, "correo"),
        ({"nombre": ""}, "nombre"),
        ({"estatus": "activo"}, "estatus"),            # no puede elegir su estatus
        ({"rol": "administrador"}, "rol"),             # ni hacerse administrador
        ({"id_productor": 1}, "id_productor"),
    ],
)
def test_datos_invalidos_regresan_400_sin_tocar_la_base(monkeypatch, cambios, mensaje):
    conexion = _usar(monkeypatch, ConexionFalsa())
    resp = registrarCuenta.lambda_handler(_registro(**cambios), None)
    assert resp["statusCode"] == 400
    assert mensaje in json.loads(resp["body"])["error"]
    assert conexion.consultas == []


def test_no_pide_sesion(monkeypatch):
    _usar(monkeypatch, ConexionFalsa([PRODUCTOR], [USUARIO]))
    evento = _registro()
    evento["headers"] = {}
    assert registrarCuenta.lambda_handler(evento, None)["statusCode"] == 201


def test_sin_base_de_datos_regresa_500(monkeypatch):
    def falla():
        raise OperationalError("sin conexión")

    monkeypatch.setattr(registrarCuenta, "obtener_conexion", falla)
    assert registrarCuenta.lambda_handler(_registro(), None)["statusCode"] == 500
