"""Estructura común de todas las Lambdas: sesión, roles y errores HTTP.

Cada Lambda se escribe así:

    @endpoint(roles=(ADMIN,))
    def lambda_handler(evento, contexto, sesion):
        ...
        raise ErrorHttp(404, "No existe...")   # se convierte en la respuesta de error
        return respuesta(200, {...})

El decorador hace, en este orden:
  1. Revisa la sesión (Authorization: Bearer <token>). Sin sesión válida: 401.
  2. Si el usuario tiene contraseña temporal, solo deja pasar a los endpoints que lo permiten: 403.
  3. Revisa que el rol esté permitido: 403.
  4. Convierte cualquier ErrorHttp en su respuesta, y cualquier error inesperado en un 500
     con el mismo formato JSON (y encabezados CORS), dejando el detalle solo en los logs.

Este módulo no importa psycopg2 ni boto3, así que lo pueden usar las Lambdas de las dos bases.
"""
import functools
import hmac
import logging
from dataclasses import dataclass

from common.respuestas import error
from common.seguridad import leer_secreto, leer_token

logger = logging.getLogger()
logger.setLevel(logging.INFO)

ADMIN = "administrador"
PRODUCTOR = "productor"
SENSOR = "sensor"  # dispositivo que manda lecturas con la llave de sensores (no es un usuario)
USUARIOS = (ADMIN, PRODUCTOR)

SIN_SESION = "Inicia sesión para continuar."
SIN_PERMISO = "No tienes permiso para hacer esto."
CAMBIO_PENDIENTE = "Cambia tu contraseña temporal para continuar."


class ErrorHttp(Exception):
    """Error que se responde tal cual al cliente: código HTTP y mensaje en español."""

    def __init__(self, codigo, mensaje):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


class SolicitudInvalida(ErrorHttp, ValueError):
    """400. También es ValueError para que el código anterior que lo atrapa siga funcionando."""

    def __init__(self, mensaje):
        super().__init__(400, mensaje)


@dataclass(frozen=True)
class Sesion:
    id_usuario: int | None
    rol: str
    id_productor: int | None = None
    debe_cambiar: bool = False

    @property
    def es_admin(self):
        return self.rol == ADMIN

    def es_dueno(self, id_productor):
        """True si es el administrador o el productor dueño de ese id_productor."""
        return self.es_admin or (self.rol == PRODUCTOR and self.id_productor == id_productor)

    def exigir_dueno(self, id_productor):
        if not self.es_dueno(id_productor):
            raise ErrorHttp(403, SIN_PERMISO)

    @classmethod
    def desde_token(cls, datos):
        try:
            id_usuario = int(datos["sub"])
        except (KeyError, TypeError, ValueError):
            return None
        rol = datos.get("rol")
        if rol not in USUARIOS:
            return None
        return cls(id_usuario, rol, datos.get("id_productor"), bool(datos.get("cambiar")))


SESION_SENSOR = Sesion(id_usuario=None, rol=SENSOR)


def _encabezado(evento, nombre):
    encabezados = evento.get("headers") or {}
    return next((v for k, v in encabezados.items() if k.lower() == nombre), None)


def _llave_sensor_valida(evento):
    """True si el encabezado x-api-key coincide con la llave de sensores configurada."""
    recibida = _encabezado(evento, "x-api-key")
    if not recibida:
        return False
    esperada = leer_secreto("SENSOR_API_KEY_SECRET_NAME", "SENSOR_API_KEY")
    return bool(esperada) and hmac.compare_digest(recibida.encode(), esperada.encode())


def leer_sesion(evento, acepta_sensor=False):
    if acepta_sensor and _llave_sensor_valida(evento):
        return SESION_SENSOR
    datos = leer_token(evento)
    return Sesion.desde_token(datos) if datos else None


def endpoint(roles=USUARIOS, publico=False, acepta_sensor=False, permite_cambio_pendiente=False):
    """Decorador de las Lambdas. Ver la explicación al inicio del módulo.

    roles:      roles que pueden usar el endpoint (por defecto administrador y productor).
    publico:    no pide sesión (solo el login). El handler recibe sesion=None.
    acepta_sensor: también acepta la llave de sensores en x-api-key (POST /lecturas).
    permite_cambio_pendiente: deja pasar a quien todavía tiene contraseña temporal.
    """

    def decorador(funcion):
        @functools.wraps(funcion)
        def lambda_handler(evento, contexto):
            evento = evento or {}
            try:
                sesion = None
                if not publico:
                    sesion = leer_sesion(evento, acepta_sensor)
                    if sesion is None:
                        raise ErrorHttp(401, SIN_SESION)
                    if sesion.debe_cambiar and not permite_cambio_pendiente:
                        raise ErrorHttp(403, CAMBIO_PENDIENTE)
                    if sesion.rol not in roles and not (acepta_sensor and sesion.rol == SENSOR):
                        raise ErrorHttp(403, SIN_PERMISO)
                return funcion(evento, contexto, sesion)
            except ErrorHttp as e:
                return error(e.codigo, e.mensaje)
            except Exception:
                logger.exception("Error inesperado en %s", funcion.__module__)
                return error(500, "Ocurrió un error inesperado. Intenta de nuevo.")

        return lambda_handler

    return decorador


def id_de_ruta(evento, que, nombre="id"):
    """Saca un id numérico positivo de la ruta o lanza 400. que: 'de la parcela', 'del productor'..."""
    valor = str((evento.get("pathParameters") or {}).get(nombre, ""))
    if valor.isdigit() and int(valor) > 0:
        return int(valor)
    raise SolicitudInvalida(f"El id {que} debe ser un número entero positivo.")


def exigir(valor_y_problema):
    """Para los validadores que regresan (valor, problema): regresa el valor o lanza 400."""
    valor, problema = valor_y_problema
    if problema:
        raise SolicitudInvalida(problema)
    return valor
