"""POST /auth/login: inicia sesión con correo y contraseña.

Cuerpo: {"correo": "...", "contrasena": "..."}
Respuesta 200: token de sesión (JWT, dura 8 horas) y los datos del usuario, incluido su rol.
El frontend manda el token en cada petición: Authorization: Bearer <token>.

Por seguridad, si el correo no existe o la contraseña está mal se responde lo mismo (401).
Un productor dado de baja (estatus inactivo) no puede entrar (403).
Tras 3 contraseñas incorrectas seguidas la cuenta se bloquea 30 minutos (429). Mientras
dure el bloqueo ni siquiera se revisa la contraseña. Un inicio de sesión correcto reinicia
el conteo.
Si debe_cambiar_contrasena es true, el token solo sirve para PUT /auth/contrasena;
cualquier otro endpoint responde 403 hasta que cambie la contraseña temporal.
"""
from common.api import endpoint
from common.catalogo import validar_correo
from common.rds import obtener_conexion, transaccion
from common.respuestas import error, respuesta
from common.seguridad import HASH_RELLENO, token_de_usuario, verificar_contrasena
from common.validaciones import leer_cuerpo

SQL_USUARIO = """
    SELECT u.id_usuario, u.nombre, u.correo, u.hash_contrasena, u.rol, u.id_productor,
           u.debe_cambiar_contrasena, p.estatus AS estatus_productor,
           COALESCE(u.bloqueado_hasta > now(), FALSE) AS bloqueado,
           CEIL(COALESCE(EXTRACT(EPOCH FROM (u.bloqueado_hasta - now())), 0) / 60) AS minutos_bloqueo
    FROM usuarios u
    LEFT JOIN productores p ON p.id_productor = u.id_productor
    WHERE u.correo = %s
"""
SQL_ACCESO = (
    "UPDATE usuarios SET ultimo_acceso = now(), intentos_fallidos = 0, bloqueado_hasta = NULL "
    "WHERE id_usuario = %s"
)
# Registra un intento fallido en un solo UPDATE, para que dos intentos al mismo tiempo
# no se pisen: Postgres bloquea la fila y el segundo UPDATE recalcula sobre el valor que
# dejó el primero (antes el conteo se calculaba en Python y uno de los dos se perdía).
#   - Si la cuenta ya quedó bloqueada (lo hizo otro intento simultáneo): no cambia nada.
#   - Si tenía un bloqueo ya vencido: el conteo empieza de nuevo en 1.
#   - Si no: suma 1. Al llegar a MAX_INTENTOS se bloquea MINUTOS_BLOQUEO minutos.
# En el SET todas las columnas se leen con su valor ANTERIOR, por eso se repite la cuenta.
SQL_FALLO = """
    UPDATE usuarios SET
        intentos_fallidos = CASE
            WHEN bloqueado_hasta > now() THEN intentos_fallidos
            WHEN bloqueado_hasta IS NOT NULL THEN 1
            ELSE intentos_fallidos + 1
        END,
        bloqueado_hasta = CASE
            WHEN bloqueado_hasta > now() THEN bloqueado_hasta
            WHEN (CASE WHEN bloqueado_hasta IS NOT NULL THEN 1 ELSE intentos_fallidos + 1 END)
                 >= %(maximo)s THEN now() + make_interval(mins => %(minutos)s)
            ELSE NULL
        END
    WHERE id_usuario = %(id_usuario)s
    RETURNING COALESCE(bloqueado_hasta > now(), FALSE) AS bloqueado,
              CEIL(COALESCE(EXTRACT(EPOCH FROM (bloqueado_hasta - now())), 0) / 60) AS minutos_bloqueo
"""

MAX_INTENTOS = 3
MINUTOS_BLOQUEO = 30

CREDENCIALES_INCORRECTAS = "Correo o contraseña incorrectos."
CUENTA_BLOQUEADA = "Cuenta bloqueada por demasiados intentos. Intenta de nuevo en {} minutos."
DATOS_INCOMPLETOS = "Escribe tu correo y tu contraseña."


@endpoint(publico=True)
def lambda_handler(evento, contexto, sesion):
    datos = leer_cuerpo(evento)
    correo, problema = validar_correo(datos.get("correo"))
    contrasena = datos.get("contrasena")
    if problema or not isinstance(contrasena, str) or not 0 < len(contrasena) <= 72:
        return error(400, DATOS_INCOMPLETOS)

    with transaccion(obtener_conexion, "No se pudo iniciar sesión.") as cursor:
        cursor.execute(SQL_USUARIO, [correo])
        usuario = cursor.fetchone()

        if usuario and usuario.get("bloqueado"):
            return error(429, CUENTA_BLOQUEADA.format(int(usuario.get("minutos_bloqueo") or MINUTOS_BLOQUEO)))

        # Si el correo no existe se verifica contra un hash de relleno para tardar lo mismo.
        correcta = verificar_contrasena(contrasena, usuario["hash_contrasena"] if usuario else HASH_RELLENO)
        if usuario is None or not correcta:
            if usuario is None:
                return error(401, CREDENCIALES_INCORRECTAS)
            cursor.execute(
                SQL_FALLO,
                {"maximo": MAX_INTENTOS, "minutos": MINUTOS_BLOQUEO, "id_usuario": usuario["id_usuario"]},
            )
            fallo = cursor.fetchone()
            if fallo and fallo["bloqueado"]:
                return error(429, CUENTA_BLOQUEADA.format(int(fallo["minutos_bloqueo"] or MINUTOS_BLOQUEO)))
            return error(401, CREDENCIALES_INCORRECTAS)
        if usuario["rol"] == "productor" and usuario["estatus_productor"] != "activo":
            return error(403, "Tu cuenta está dada de baja. Comunícate con el administrador.")

        cursor.execute(SQL_ACCESO, [usuario["id_usuario"]])

    return respuesta(
        200,
        {
            "token": token_de_usuario(usuario, usuario["debe_cambiar_contrasena"]),
            "usuario": {
                "id_usuario": usuario["id_usuario"],
                "nombre": usuario["nombre"],
                "correo": usuario["correo"],
                "rol": usuario["rol"],
                "id_productor": usuario["id_productor"],
                "debe_cambiar_contrasena": usuario["debe_cambiar_contrasena"],
            },
        },
    )
