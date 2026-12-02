"""Acceso a la tabla de lecturas en DynamoDB.

En local, DYNAMODB_ENDPOINT_URL apunta a DynamoDB Local (http://localhost:8000).
En AWS esa variable no se define y se usa la tabla real.
"""
import logging
import os
from contextlib import contextmanager

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from common.api import ErrorHttp

logger = logging.getLogger()


def obtener_tabla():
    nombre = os.environ["DYNAMODB_TABLA_LECTURAS"]
    region = os.environ.get("AWS_REGION")
    endpoint = os.environ.get("DYNAMODB_ENDPOINT_URL")
    if endpoint:
        # DynamoDB Local acepta cualquier credencial; así no se usan las de AWS.
        recurso = boto3.resource(
            "dynamodb",
            region_name=region or "us-east-1",
            endpoint_url=endpoint,
            aws_access_key_id="local",
            aws_secret_access_key="local",
        )
    else:
        recurso = boto3.resource("dynamodb", region_name=region)
    return recurso.Table(nombre)


@contextmanager
def operacion(mensaje_error, si_no_cumple=None):
    """Envuelve una operación de DynamoDB y convierte sus errores en respuestas HTTP.

    si_no_cumple: (codigo, mensaje) que se responde cuando falla la ConditionExpression,
                  por ejemplo (404, "No existe...") o (409, "Ya existe...").
    Cualquier otro error de DynamoDB se registra en los logs y se responde 500 con mensaje_error.

        with operacion("No se pudo guardar la lectura.", si_no_cumple=(409, "Ya existe...")):
            tabla.put_item(...)
    """
    try:
        yield
    except ClientError as e:
        if si_no_cumple and e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise ErrorHttp(*si_no_cumple) from e
        logger.exception(mensaje_error)
        raise ErrorHttp(500, mensaje_error) from e
    except BotoCoreError as e:
        logger.exception(mensaje_error)
        raise ErrorHttp(500, mensaje_error) from e
