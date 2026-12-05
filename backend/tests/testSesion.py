"""Hotfix de sesión: todos los endpoints piden token y respetan el rol y el dueño de los datos."""
import json
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from common import api
from common.seguridad import verificar_token
from lambdas.auth import cambiarContrasena, iniciarSesion
from lambdas.catalogo import (
    actualizarParcela,
    actualizarProductor,
    crearParcela,
    crearProductor,
    eliminarParcela,
    eliminarProductor,
    obtenerParcelas,
    obtenerParcelasProductor,
    obtenerProductores,
    obtenerSensoresParcela,
)
from lambdas.lecturas import actualizarLectura, crearLectura, eliminarLectura, obtenerLecturas
from common.seguridad import cifrar_contrasena
from tests.conexionFalsa import ConexionFalsa
from tests.sesiones import admin, productor

FECHA = datetime(2026, 11, 24, 18, 30, tzinfo=timezone.utc)
LLAVE_SENSORES = "llave-de-sensores-solo-para-pytest-0123456789"

PROTEGIDOS = [
    cambiarContrasena,
    actualizarParcela,
    actualizarProductor,
    crearParcela,
    crearProductor,
    eliminarParcela,
    eliminarProductor,
    obtenerParcelas,
    obtenerParcelasProductor,
    obtenerProductores,
    obtenerSensoresParcela,
    actualizarLectura,
    crearLectura,
    eliminarLectura,
    obtenerLecturas,
]


def _evento(encabezados=None, id_ruta=None, cuerpo=None, **extra):
    evento = {"headers": encabezados or {}, **extra}
    if id_ruta is not None:
        evento["pathParameters"] = {"id": str(id_ruta)}
    if cuerpo is not None:
        evento["body"] = json.dumps(cuerpo)
    return evento


def _usar(monkeypatch, modulo, conexion):
    monkeypatch.setattr(modulo, "obtener_conexion", lambda: conexion)
    return conexion


def _sin_base(monkeypatch, modulo):
    """Si el endpoint llega a tocar la base, la prueba falla."""

    def no_debe_conectar():
        raise AssertionError("no debía llegar a la base de datos")

    for nombre in ("obtener_conexion", "obtener_tabla"):
        if hasattr(modulo, nombre):
            monkeypatch.setattr(modulo, nombre, no_debe_conectar)


def _codigo(respuesta):
    return respuesta["statusCode"]


# ---------- Sin sesión: 401 en todo, sin tocar la base ----------

@pytest.mark.parametrize("modulo", PROTEGIDOS, ids=lambda m: m.__name__.rsplit(".", 1)[1])
def test_sin_token_responde_401(monkeypatch, modulo):
    _sin_base(monkeypatch, modulo)
    respuesta = modulo.lambda_handler(_evento(id_ruta=1, cuerpo={}), None)
    assert _codigo(respuesta) == 401
    assert json.loads(respuesta["body"]) == {"error": api.SIN_SESION}
    assert respuesta["headers"]["Access-Control-Allow-Origin"] == "*"


@pytest.mark.parametrize("modulo", PROTEGIDOS, ids=lambda m: m.__name__.rsplit(".", 1)[1])
def test_token_falso_responde_401(monkeypatch, modulo):
    _sin_base(monkeypatch, modulo)
    evento = _evento({"Authorization": "Bearer a.b.c"}, id_ruta=1, cuerpo={})
    assert _codigo(modulo.lambda_handler(evento, None)) == 401


def test_el_login_no_pide_token(monkeypatch):
    _usar(monkeypatch, iniciarSesion, ConexionFalsa([]))
    evento = _evento(cuerpo={"correo": "nadie@ejemplo.com", "contrasena": "Inagri2026"})
    assert _codigo(iniciarSesion.lambda_handler(evento, None)) == 401  # credenciales, no sesión


# ---------- Contraseña temporal ----------

def test_el_login_marca_la_contrasena_temporal_en_el_token(monkeypatch):
    usuario = {
        "id_usuario": 5, "nombre": "Rosa", "correo": "rosa@ejemplo.com", "rol": "productor",
        "id_productor": 4, "debe_cambiar_contrasena": True, "estatus_productor": "activo",
        "hash_contrasena": cifrar_contrasena("Inagri2026"),
    }
    _usar(monkeypatch, iniciarSesion, ConexionFalsa([usuario], []))
    evento = _evento(cuerpo={"correo": "rosa@ejemplo.com", "contrasena": "Inagri2026"})
    token = json.loads(iniciarSesion.lambda_handler(evento, None)["body"])["token"]
    assert verificar_token(token)["cambiar"] is True


def test_con_contrasena_temporal_solo_puede_cambiarla(monkeypatch):
    _sin_base(monkeypatch, obtenerParcelasProductor)
    evento = _evento(productor(id_productor=4, cambiar=True), id_ruta=4)
    respuesta = obtenerParcelasProductor.lambda_handler(evento, None)
    assert _codigo(respuesta) == 403
    assert json.loads(respuesta["body"]) == {"error": api.CAMBIO_PENDIENTE}


def test_cambiar_la_contrasena_temporal_regresa_un_token_sin_restriccion(monkeypatch):
    _usar(monkeypatch, cambiarContrasena, ConexionFalsa([{"hash_contrasena": cifrar_contrasena("Inagri2026")}], []))
    evento = _evento(
        productor(id_productor=4, id_usuario=5, cambiar=True),
        cuerpo={"contrasena_actual": "Inagri2026", "contrasena_nueva": "Maiz2027x"},
    )
    respuesta = cambiarContrasena.lambda_handler(evento, None)
    assert _codigo(respuesta) == 200
    datos = verificar_token(json.loads(respuesta["body"])["token"])
    assert datos["cambiar"] is False
    assert (datos["sub"], datos["rol"], datos["id_productor"]) == ("5", "productor", 4)


# ---------- Productores: el productor solo ve y edita lo suyo ----------

@pytest.mark.parametrize(
    "modulo, id_ruta, cuerpo",
    [
        (obtenerProductores, None, None),        # la lista completa es del administrador
        (obtenerProductores, 2, None),           # otro productor
        (crearProductor, None, {"nombre": "X", "correo": "x@ejemplo.com"}),
        (eliminarProductor, 1, None),            # ni siquiera a sí mismo
        (actualizarProductor, 2, {"nombre": "Otro"}),
        (actualizarProductor, 1, {"estatus": "activo"}),  # no puede cambiar su estatus
        (obtenerParcelasProductor, 2, None),
    ],
)
def test_productor_sin_permiso_responde_403(monkeypatch, modulo, id_ruta, cuerpo):
    _sin_base(monkeypatch, modulo)
    evento = _evento(productor(id_productor=1), id_ruta=id_ruta, cuerpo=cuerpo)
    respuesta = modulo.lambda_handler(evento, None)
    assert _codigo(respuesta) == 403
    assert json.loads(respuesta["body"]) == {"error": api.SIN_PERMISO}


def test_productor_ve_sus_datos(monkeypatch):
    fila = {"id_productor": 1, "nombre": "Juan", "estatus": "activo", "fecha_alta": FECHA, "total_parcelas": 2}
    conexion = _usar(monkeypatch, obtenerProductores, ConexionFalsa([fila]))
    respuesta = obtenerProductores.lambda_handler(_evento(productor(id_productor=1), id_ruta=1), None)
    assert _codigo(respuesta) == 200
    assert conexion.consultas[0][1] == [1]


def test_productor_actualiza_sus_datos_personales(monkeypatch):
    fila = {"id_productor": 1, "nombre": "Juan", "telefono": "7770000000", "fecha_alta": FECHA}
    conexion = _usar(monkeypatch, actualizarProductor, ConexionFalsa([fila]))
    evento = _evento(productor(id_productor=1), id_ruta=1, cuerpo={"telefono": "7770000000"})
    assert _codigo(actualizarProductor.lambda_handler(evento, None)) == 200
    assert conexion.consultas[0][1] == ["7770000000", 1]


# ---------- Parcelas ----------

PARCELA = {
    "id_parcela": 3, "id_productor": 1, "nombre": "Sur", "ubicacion": None,
    "superficie_ha": Decimal("2.00"), "fecha_alta": FECHA,
}


def test_productor_crea_parcela_a_su_nombre_sin_mandar_id_productor(monkeypatch):
    conexion = _usar(monkeypatch, crearParcela, ConexionFalsa([PARCELA]))
    evento = _evento(productor(id_productor=1), cuerpo={"nombre": "Sur", "superficie_ha": 2})
    assert _codigo(crearParcela.lambda_handler(evento, None)) == 201
    sql, valores = conexion.consultas[0]
    assert "id_productor" in sql and 1 in valores


def test_productor_no_crea_parcelas_de_otro(monkeypatch):
    _sin_base(monkeypatch, crearParcela)
    evento = _evento(productor(id_productor=1), cuerpo={"id_productor": 2, "nombre": "X", "superficie_ha": 1})
    assert _codigo(crearParcela.lambda_handler(evento, None)) == 403


def test_productor_solo_actualiza_sus_parcelas(monkeypatch):
    conexion = _usar(monkeypatch, actualizarParcela, ConexionFalsa([]))  # el UPDATE no encuentra fila
    evento = _evento(productor(id_productor=1), id_ruta=9, cuerpo={"nombre": "Nueva"})
    assert _codigo(actualizarParcela.lambda_handler(evento, None)) == 404
    sql, valores = conexion.consultas[0]
    assert "WHERE id_parcela = %s AND id_productor = %s" in sql
    assert valores == ["Nueva", 9, 1]


def test_productor_no_pasa_su_parcela_a_otro(monkeypatch):
    _sin_base(monkeypatch, actualizarParcela)
    evento = _evento(productor(id_productor=1), id_ruta=3, cuerpo={"id_productor": 2})
    assert _codigo(actualizarParcela.lambda_handler(evento, None)) == 403


def test_productor_solo_elimina_sus_parcelas(monkeypatch):
    conexion = _usar(monkeypatch, eliminarParcela, ConexionFalsa([{"id_parcela": 3}]))
    assert _codigo(eliminarParcela.lambda_handler(_evento(productor(id_productor=1), id_ruta=3), None)) == 200
    sql, valores = conexion.consultas[0]
    assert "AND id_productor = %s" in sql
    assert valores == [3, 1]


def test_admin_elimina_cualquier_parcela(monkeypatch):
    conexion = _usar(monkeypatch, eliminarParcela, ConexionFalsa([{"id_parcela": 3}]))
    assert _codigo(eliminarParcela.lambda_handler(_evento(admin(), id_ruta=3), None)) == 200
    assert "id_productor" not in conexion.consultas[0][0]


def test_productor_lista_solo_sus_parcelas(monkeypatch):
    conexion = _usar(monkeypatch, obtenerParcelas, ConexionFalsa([]))
    assert _codigo(obtenerParcelas.lambda_handler(_evento(productor(id_productor=7)), None)) == 200
    sql, valores = conexion.consultas[0]
    assert "WHERE pa.id_productor = %s" in sql and valores == [7]


@pytest.mark.parametrize("modulo", [obtenerParcelas, obtenerSensoresParcela])
def test_productor_no_ve_parcelas_de_otro(monkeypatch, modulo):
    ajena = {**PARCELA, "id_productor": 2, "productor": "Otro"}
    conexion = _usar(monkeypatch, modulo, ConexionFalsa([ajena]))
    respuesta = modulo.lambda_handler(_evento(productor(id_productor=1), id_ruta=3), None)
    assert _codigo(respuesta) == 403
    assert len(conexion.consultas) == 1  # no siguió con los sensores
    assert conexion.revertida


# ---------- Lecturas ----------

class TablaFalsa:
    def __init__(self):
        self.items, self.llamadas = [], []

    def put_item(self, Item, ConditionExpression):
        self.items.append(Item)

    def update_item(self, **argumentos):
        self.llamadas.append(argumentos)
        return {"Attributes": {**argumentos["Key"], "humedad": Decimal("1")}}

    def delete_item(self, **argumentos):
        self.llamadas.append(argumentos)


@pytest.fixture
def tabla(monkeypatch):
    falsa = TablaFalsa()
    for modulo in (crearLectura, actualizarLectura, eliminarLectura):
        monkeypatch.setattr(modulo, "obtener_tabla", lambda: falsa)
    return falsa


def _sensor_de(monkeypatch, modulo, id_productor):
    """Simula en RDS que el sensor existe y es de id_productor (una conexión nueva por llamada)."""
    monkeypatch.setattr(modulo, "obtener_conexion", lambda: ConexionFalsa([{"id_productor": id_productor}]))


LECTURA = {"id_sensor": 3, "humedad": 40, "temperatura": 22}


def test_sensor_con_llave_registra_lectura(monkeypatch, tabla):
    monkeypatch.setenv("SENSOR_API_KEY", LLAVE_SENSORES)
    _sensor_de(monkeypatch, crearLectura, 1)
    evento = _evento({"x-api-key": LLAVE_SENSORES}, cuerpo={**LECTURA, "origen": "manual"})
    assert _codigo(crearLectura.lambda_handler(evento, None)) == 201
    assert tabla.items[0]["origen"] == "sensor"  # la llave de sensores siempre es origen sensor
    assert "id_usuario" not in tabla.items[0]


@pytest.mark.parametrize("configurada, enviada", [(LLAVE_SENSORES, "otra-llave"), ("", ""), ("", "x")])
def test_llave_de_sensores_incorrecta_o_sin_configurar(monkeypatch, tabla, configurada, enviada):
    monkeypatch.setenv("SENSOR_API_KEY", configurada)
    evento = _evento({"x-api-key": enviada}, cuerpo=LECTURA)
    assert _codigo(crearLectura.lambda_handler(evento, None)) == 401
    assert tabla.items == []


def test_la_llave_de_sensores_no_sirve_para_otros_endpoints(monkeypatch):
    monkeypatch.setenv("SENSOR_API_KEY", LLAVE_SENSORES)
    _sin_base(monkeypatch, obtenerLecturas)
    evento = _evento({"x-api-key": LLAVE_SENSORES}, id_ruta=3)
    assert _codigo(obtenerLecturas.lambda_handler(evento, None)) == 401


def test_lectura_manual_guarda_quien_la_registro(monkeypatch, tabla):
    _sensor_de(monkeypatch, crearLectura, 1)
    evento = _evento(productor(id_productor=1, id_usuario=2), cuerpo=LECTURA)
    assert _codigo(crearLectura.lambda_handler(evento, None)) == 201
    assert tabla.items[0]["origen"] == "manual"
    assert tabla.items[0]["id_usuario"] == 2


def _evento_lectura(encabezados, cuerpo=None):
    evento = _evento(encabezados, cuerpo=cuerpo)
    evento["pathParameters"] = {"id": "3", "fechaHora": "2026-11-24T18:30:00Z"}
    return evento


@pytest.mark.parametrize("modulo, cuerpo", [(actualizarLectura, {"humedad": 41}), (eliminarLectura, None)])
def test_productor_solo_modifica_sus_lecturas_manuales(tabla, modulo, cuerpo):
    respuesta = modulo.lambda_handler(_evento_lectura(productor(id_usuario=2), cuerpo), None)
    assert _codigo(respuesta) == 200
    llamada = tabla.llamadas[0]
    assert llamada["ConditionExpression"] == "attribute_exists(id_sensor) AND id_usuario = :yo"
    assert llamada["ExpressionAttributeValues"][":yo"] == 2


@pytest.mark.parametrize("modulo, cuerpo", [(actualizarLectura, {"humedad": 41}), (eliminarLectura, None)])
def test_admin_modifica_cualquier_lectura(tabla, modulo, cuerpo):
    assert _codigo(modulo.lambda_handler(_evento_lectura(admin(), cuerpo), None)) == 200
    assert tabla.llamadas[0]["ConditionExpression"] == "attribute_exists(id_sensor)"


# ---------- Errores inesperados ----------

def test_error_inesperado_responde_500_en_json(monkeypatch):
    def explota():
        raise RuntimeError("detalle interno")

    monkeypatch.setattr(obtenerLecturas, "obtener_tabla", explota)
    _sensor_de(monkeypatch, obtenerLecturas, 1)
    respuesta = obtenerLecturas.lambda_handler(_evento(admin(), id_ruta=3), None)
    assert _codigo(respuesta) == 500
    assert "detalle interno" not in respuesta["body"]
    assert respuesta["headers"]["Content-Type"] == "application/json"


def test_token_con_rol_desconocido_responde_401(monkeypatch):
    from tests.sesiones import encabezados

    _sin_base(monkeypatch, obtenerLecturas)
    evento = _evento(encabezados(rol="sensor"), id_ruta=3)
    assert _codigo(obtenerLecturas.lambda_handler(evento, None)) == 401
