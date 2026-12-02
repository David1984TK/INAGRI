"""Formato público de una lectura (sin atributos internos como expira_en)."""

CAMPOS_PUBLICOS = ("fecha_hora", "humedad", "temperatura", "origen", "registrado_por", "id_parcela", "id_usuario")


def lectura_publica(item):
    return {campo: item[campo] for campo in CAMPOS_PUBLICOS if campo in item}


NO_EXISTE = "No existe una lectura de ese sensor con esa fecha y hora."


def condicion_de_dueno(sesion):
    """ConditionExpression para modificar o borrar una lectura que ya existe.

    El administrador puede con cualquiera. Un productor solo con las lecturas manuales
    que él registró (id_usuario). Si no se cumple, DynamoDB no toca nada y se responde 404.
    Regresa (expresion, valores) para ConditionExpression y ExpressionAttributeValues.
    """
    if sesion.es_admin:
        return "attribute_exists(id_sensor)", {}
    return "attribute_exists(id_sensor) AND id_usuario = :yo", {":yo": sesion.id_usuario}
