# INAGRI: backend

Lambdas en Python para la API de INAGRI.

## Estructura

```
backend/
├── lambdas/
│   ├── lecturas/     # Lambdas de DynamoDB (lecturas de sensores)
│   └── catalogo/     # Lambdas de RDS (productores, parcelas, cultivos, ciclos)
├── common/           # código compartido entre Lambdas
├── sql/              # scripts SQL de RDS (tablas, llaves, usuario limitado)
├── scripts/          # carga de datos inventados
└── tests/
```

## Preparar el entorno

Desde la carpeta `backend/`:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements-dev.txt
```

```bash
cp .env.example .env
```

Después llena los valores de `.env`. Para salir del entorno virtual: `deactivate`.

## Pruebas

```bash
pytest
```

## Correr todo en local (sin gastar en AWS)

Hace falta Docker Desktop. En `.env` pon una contraseña en `DB_PASSWORD`, otra en `DB_ADMIN_PASSWORD`, una llave de al menos 32 caracteres en `TOKEN_SECRET` y otra en `SENSOR_API_KEY`.

1. Levantar Postgres (en lugar de RDS) y DynamoDB Local. La primera vez se crean las tablas, el usuario limitado y los datos de demostración (`sql/`).

   ```bash
   docker compose up -d
   ```

2. Crear la tabla de lecturas en DynamoDB Local y cargarle las lecturas inventadas. DynamoDB Local guarda todo en memoria: repetir este paso cada vez que se reinicie el contenedor.

   ```bash
   python scripts/crearTablaLocal.py
   python scripts/cargarLecturas.py --cargar
   ```

3. Levantar la API local, que llama a las Lambdas igual que API Gateway:

   ```bash
   python scripts/servidorLocal.py
   ```

   Queda en `http://localhost:3001`. Ejemplos: `GET /productores/1/parcelas`, `GET /sensores/3/lecturas?horas=24`. Primero inicia sesión con `POST /auth/login` y manda el token en `Authorization: Bearer <token>`.

4. En otra terminal (también con `.venv` activo), encender el simulador de sensores. Manda una lectura por sensor cada 5 minutos a `POST /lecturas`, como lo harían los sensores reales, con la llave `SENSOR_API_KEY` del `.env`. Sin él, todos los sensores salen "sin señal", porque `cargarLecturas.py` solo deja lecturas de cada hora.

   ```bash
   python scripts/simularSensores.py
   ```

   El sensor 4 no manda lecturas a propósito, para que la Parcela Sur muestre un sensor sin señal como en los bocetos. Con `--todos` se incluye.

Para apagar las bases: `docker compose down`. Para borrar los datos de Postgres y volver a correr los scripts SQL: `docker compose down -v`.

Importante: mientras `DYNAMODB_ENDPOINT_URL` tenga valor, los scripts usan DynamoDB Local. Para cargar datos en la tabla real de AWS, deja esa variable vacía.

## Endpoints

Todos piden sesión (`Authorization: Bearer <token>`) salvo el login. Sin token o con uno vencido responden 401; sin permiso, 403.
"Productor: lo suyo" quiere decir que solo puede usarlo con su propio `id_productor` o con sus parcelas.

| Método | Ruta | Lambda | Base | Quién |
|---|---|---|---|---|
| POST | `/auth/login` | `auth/iniciarSesion` | RDS | Cualquiera (sin token) |
| POST | `/auth/registro` (Crear cuenta) | `auth/registrarCuenta` | RDS | Cualquiera (sin token); solo crea productores |
| PUT | `/auth/contrasena` | `auth/cambiarContrasena` | RDS | Cualquier sesión, también con contraseña temporal |
| POST | `/lecturas` | `lecturas/crearLectura` | DynamoDB | Sensores (`x-api-key`) y usuarios (lectura manual) |
| GET | `/sensores/{id}/lecturas?horas=24` | `lecturas/obtenerLecturas` | DynamoDB | Administrador y productor |
| PUT | `/sensores/{id}/lecturas/{fechaHora}` | `lecturas/actualizarLectura` | DynamoDB | Administrador; productor: sus lecturas manuales |
| DELETE | `/sensores/{id}/lecturas/{fechaHora}` | `lecturas/eliminarLectura` | DynamoDB | Administrador; productor: sus lecturas manuales |
| GET | `/productores` | `catalogo/obtenerProductores` | RDS | Administrador |
| GET | `/productores/{id}` | `catalogo/obtenerProductores` | RDS | Administrador; productor: lo suyo |
| POST | `/productores` (también crea su cuenta) | `catalogo/crearProductor` | RDS | Administrador |
| PUT | `/productores/{id}` | `catalogo/actualizarProductor` | RDS | Administrador; productor: sus datos, sin `estatus` |
| DELETE | `/productores/{id}` | `catalogo/eliminarProductor` | RDS | Administrador |
| GET | `/productores/{id}/parcelas` (Mis parcelas) | `catalogo/obtenerParcelasProductor` | RDS + DynamoDB | Administrador; productor: lo suyo |
| GET | `/cultivos` | `catalogo/obtenerCultivos` | RDS | Administrador y productor |
| GET | `/parcelas` | `catalogo/obtenerParcelas` | RDS | Administrador (todas); productor (las suyas) |
| GET | `/parcelas/{id}` | `catalogo/obtenerParcelas` | RDS | Administrador; productor: lo suyo |
| GET | `/parcelas/{id}/sensores` (Detalle de parcela) | `catalogo/obtenerSensoresParcela` | RDS + DynamoDB | Administrador; productor: lo suyo |
| POST | `/parcelas` | `catalogo/crearParcela` | RDS | Administrador; productor: a su nombre |
| PUT | `/parcelas/{id}` | `catalogo/actualizarParcela` | RDS | Administrador; productor: lo suyo |
| DELETE | `/parcelas/{id}` | `catalogo/eliminarParcela` | RDS | Administrador; productor: lo suyo |

## Mis parcelas y Detalle de parcela

Estas dos Lambdas juntan las dos bases: de RDS sacan las parcelas, el ciclo en curso, el rango ideal del cultivo y los sensores, y de DynamoDB la última lectura de cada sensor (una consulta con `Limit=1` por sensor). La lógica está en `common/monitoreo.py`:

- `POST /parcelas` y `PUT /parcelas/{id}` aceptan además `ciclo`: `{"id_cultivo", "fecha_siembra", "fecha_cosecha_estimada", "estado"}` (fechas `AAAA-MM-DD`; `estado` es `planeado`, `en_curso`, `cosechado` o `cancelado`). Se guarda en la misma transacción que la parcela: actualiza el ciclo planeado o en curso, o crea uno. 404 si el cultivo no existe.
- `DELETE /parcelas/{id}` borra también los ciclos de siembra de la parcela. Solo responde 409 si la parcela todavía tiene sensores asignados.
- Cada parcela muestra su ciclo actual: el en curso o, si no hay, el planeado. Un ciclo planeado todavía no genera alertas de rango.
- Mis parcelas regresa en cada parcela `tendencia: {"humedad": [...], "temperatura": [...]}` con el promedio por hora de sus sensores en las últimas 24 h, para las minigráficas.
- Un sensor está `en_linea` si mandó una lectura en los últimos 15 minutos (`MINUTOS_SIN_SENAL`), `sin_senal` si no, e `inactivo` si se dio de baja.
- La parcela usa el promedio de la última lectura de sus sensores en línea.
- La parcela queda en `requiere_atencion` si la humedad o la temperatura salen del rango ideal del cultivo, o si tiene sensores sin señal. Si no hay ningún sensor en línea queda en `sin_datos`, y si todo está bien en `optima`.
- En AWS, el rol de estas dos Lambdas necesita permiso `dynamodb:Query` sobre la tabla de lecturas, además de leer el secreto de RDS.
- En AWS, todas las Lambdas necesitan leer el secreto de la llave de los tokens (`TOKEN_SECRET_NAME`), y `crearLectura` también el de la llave de sensores (`SENSOR_API_KEY_SECRET_NAME`).
- `crearLectura` y `obtenerLecturas` también consultan RDS (secreto `RDS_SECRET_NAME`) para revisar el sensor: su paquete debe incluir `psycopg2`, igual que las Lambdas de catálogo.

## Inicio de sesión y permisos

- `POST /auth/login` con `{"correo", "contrasena"}` regresa `token` y `usuario` (con `rol`, `id_productor` y `debe_cambiar_contrasena`).
- El frontend guarda el token y lo manda en cada petición: `Authorization: Bearer <token>`. Dura 8 horas.
- Tras 3 contraseñas incorrectas seguidas la cuenta se bloquea 30 minutos: el login responde **429** con el mensaje de cuántos minutos faltan, aunque la contraseña sea correcta. Un inicio de sesión correcto reinicia el conteo. Si el correo no existe siempre responde 401.
- Si `debe_cambiar_contrasena` es `true`, ese token solo sirve para `PUT /auth/contrasena`; los demás endpoints responden 403 con "Cambia tu contraseña temporal para continuar.". Al cambiarla, la respuesta trae un `token` nuevo que el frontend debe guardar en lugar del anterior.
- Las contraseñas se guardan cifradas con scrypt (`common/seguridad.py`). La llave de los tokens va en `TOKEN_SECRET` (local) o en Secrets Manager (`TOKEN_SECRET_NAME`, en AWS).
- `POST /auth/registro` (botón "Crear cuenta" del login) con `{"nombre", "correo", "contrasena"}` y, si quiere, `telefono` y `comunidad`. Crea el productor y su cuenta con la contraseña que eligió, y regresa lo mismo que el login (`token` y `usuario`) para que entre de inmediato. Solo crea productores activos; 409 si el correo ya tiene cuenta.
- Al dar de alta un productor (`POST /productores`) se crea su cuenta con una contraseña temporal, que se regresa una sola vez en `acceso.contrasena_temporal`.

### Lecturas de sensores y lecturas manuales

- Los sensores (y `scripts/simularSensores.py`) mandan la llave de sensores en el encabezado `x-api-key`. Va en `SENSOR_API_KEY` (local) o en Secrets Manager (`SENSOR_API_KEY_SECRET_NAME`, en AWS). Esas lecturas se guardan con `origen: "sensor"`.
- Un usuario con sesión también puede registrar lecturas (objetivo 5, lecturas manuales a una hora específica: manda `fecha_hora`). Se guardan con `origen: "manual"` y su `id_usuario`. Un productor solo puede corregir o borrar sus lecturas manuales; el administrador, cualquiera.
- `POST /lecturas` y `GET /sensores/{id}/lecturas` revisan en RDS que el sensor exista (404 "El sensor no existe."). Un productor solo puede registrar lecturas manuales y consultar lecturas de sus propios sensores (403 si es de otro). Con la llave de sensores basta con que el sensor exista.

### Cómo está armado (para quien agregue una Lambda nueva)

Todas las Lambdas usan el decorador `endpoint` de `common/api.py`, que revisa la sesión y el rol, y convierte los errores en respuestas JSON:

```python
from common.api import ADMIN, endpoint, exigir, id_de_ruta
from common.rds import obtener_conexion, transaccion

@endpoint(roles=(ADMIN,))          # sin roles: administrador y productor
def lambda_handler(evento, contexto, sesion):
    id_parcela = id_de_ruta(evento, "de la parcela")   # 400 si no es válido
    sesion.exigir_dueno(id_productor)                   # 403 si no es suyo
    with transaccion(obtener_conexion, "No se pudo ...", {errors.UniqueViolation: (409, "...")}) as cursor:
        cursor.execute(...)
```

- `transaccion` (RDS) y `operacion` (DynamoDB, en `common/dynamo.py`) reemplazan el `try/except` que cada Lambda repetía: traducen los errores conocidos a 404/409 y el resto a 500, y dejan el detalle solo en los logs.
- Cualquier error inesperado responde 500 en JSON con los encabezados CORS, para que el navegador pueda leerlo.

### Pendiente

- Los tokens no se pueden revocar: si se da de baja a un productor, su token sigue sirviendo hasta que caduque (8 horas como máximo).

## Base relacional (RDS)

- `sql/01_tablas.sql`: productores, parcelas, sensores, cultivos, ciclos_siembra y usuarios, con llaves foráneas.
- `sql/02_usuario.sql`: usuario `inagri_app`, que solo puede SELECT, INSERT, UPDATE y DELETE. La contraseña se pasa con `-v clave_app='...'`.
- `sql/03_datos_demo.sql`: 5 productores, 10 parcelas, 10 sensores (los mismos id que usa `cargarLecturas.py`), cultivos con su rango ideal, ciclos y cuentas de acceso.
- `sql/04_bloqueoLogin.sql`: solo para bases creadas antes del bloqueo de login; agrega las columnas `intentos_fallidos` y `bloqueado_hasta` a `usuarios`. Se puede correr más de una vez. Las bases nuevas ya las traen en `01_tablas.sql`.

Cuentas de demostración (contraseña de todas: `Inagri2026`):

| Correo | Rol | Nota |
|---|---|---|
| `admin@inagri.com` | administrador | |
| `juan.perez@ejemplo.com` | productor | Parcela Sur y Parcela Río |
| `maria.lopez@ejemplo.com` | productor | Parcela Norte |
| `rosa.hernandez@ejemplo.com` | productor | debe cambiar su contraseña al entrar |
| `luis.garcia@ejemplo.com` | productor | dado de baja, no puede entrar |

En RDS se corren igual, con el usuario administrador:

```bash
psql -h <endpoint-rds> -U <admin> -d inagri -f sql/01_tablas.sql
psql -h <endpoint-rds> -U <admin> -d inagri -v clave_app='<contraseña>' -f sql/02_usuario.sql
psql -h <endpoint-rds> -U <admin> -d inagri -f sql/03_datos_demo.sql
```

## Notas

- No guardar credenciales en el código ni en el repositorio. Las de RDS van en Secrets Manager.
- Versión de Python de las Lambdas: por confirmar contra los runtimes que ofrece AWS.
