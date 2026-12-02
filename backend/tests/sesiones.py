"""Encabezados con token para armar eventos de prueba con sesión iniciada."""
from common.seguridad import crear_token


def encabezados(rol="administrador", id_usuario=1, id_productor=None, cambiar=False):
    token = crear_token(
        {"sub": str(id_usuario), "rol": rol, "id_productor": id_productor, "cambiar": cambiar}
    )
    return {"Authorization": f"Bearer {token}"}


def admin():
    return encabezados()


def productor(id_productor=1, id_usuario=2, cambiar=False):
    return encabezados("productor", id_usuario, id_productor, cambiar)
