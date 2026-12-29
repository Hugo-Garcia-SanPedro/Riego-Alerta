# RiegoAlerta

[![CI](https://github.com/USUARIO/riegoalerta/actions/workflows/ci.yml/badge.svg)](https://github.com/USUARIO/riegoalerta/actions/workflows/ci.yml)

Plataforma de servicios para mantener las bombas de riego de una cooperativa. Si una bomba supera su umbral de vibración en tres lecturas seguidas, el sistema abre una alerta. El encargado solicita entonces una revisión, y la plataforma reserva la pieza, asigna un técnico y avisa al sistema de la cooperativa.

Práctica final de Arquitecturas Orientadas a Servicios, curso 2026/2027. Escuela Politécnica Superior de Zamora, Universidad de Salamanca.

## Estado

En construcción. Este documento describe el sistema terminado, así que hasta cerrar H3 habrá partes que todavía no funcionen.

- [ ] **H0** Propuesta aprobada
- [ ] **H1** Contratos, diagramas, ADR, amenazas y plan de pruebas
- [ ] **H2** Una lectura entra autenticada por el gateway y llega a Órdenes
- [ ] **H3** Proceso completo, seguridad, resiliencia y segunda versión de un contrato
- [ ] **H4** Entrega y defensa

## Arquitectura

```mermaid
flowchart LR
    C[Encargado y sensores] --> G[Gateway]
    G <--> K[Keycloak]
    G --> M[Monitorización]
    G --> O[Órdenes]
    G -->|mTLS| A[Almacén]
    O --> M
    O -->|mTLS| A
    O --> AG[Agenda]
    O --> AD[Adaptador]
    G --> AD
    AD -->|XML-RPC| L[Catálogo legado]
    M -->|alerta detectada| R[(RabbitMQ)]
    R --> O
    O -->|orden confirmada| R
    R --> N[Notificador]
    N -->|webhook firmado| S[Sistema de la cooperativa]
```

| Servicio | Responsabilidad | Datos propios |
|---|---|---|
| Monitorización | Evalúa las lecturas y abre una alerta por episodio | Bombas, umbrales, lecturas, alertas |
| Órdenes | Coordina la revisión y la deshace si algo falla | Órdenes, pasos, eventos pendientes |
| Almacén | Existencias, reservas y ficha de repuestos | Repuestos, reservas |
| Agenda | Asigna técnico y franja sin solapes | Técnicos, citas |

Cada servicio tiene su esquema y su usuario de PostgreSQL. Ninguno puede leer los datos de otro.

## Requisitos

- Git y Docker con Compose. En Windows y macOS, Docker Desktop. Probado con Docker Compose VERSIÓN.
- Recomendado: 4 GB de memoria para Docker.
- Puertos 8000, 8080 y 15672 libres.

No hace falta instalar Python: las pruebas también corren en un contenedor. Los comandos son de Bash; en Windows, Git Bash.

## Arranque

```bash
git clone https://github.com/USUARIO/riegoalerta.git
cd riegoalerta
docker compose up --build --wait
```

La primera vez tarda varios minutos, porque descarga las imágenes. El comando termina cuando todos los servicios están sanos, y devuelve un error si alguno no arranca. Para ver el estado:

```bash
docker compose ps
```

### Direcciones y credenciales de laboratorio

| Qué | Dirección | Usuario | Contraseña |
|---|---|---|---|
| Gateway, única entrada de los clientes | http://localhost:8000 | `encargado` o `consulta` | `lab` |
| Panel de RabbitMQ | http://localhost:15672 | `riego` | `lab` |
| Consola de Keycloak | http://localhost:8080 | `admin` | `lab` |

`encargado` puede consultar y solicitar revisiones; `consulta` solo puede consultar. Además del token, cada aplicación envía su API Key:

| API Key | Aplicación | Cuota |
|---|---|---|
| `panel-lab` | Panel del encargado | 100 peticiones cada 10 s |
| `sensores-lab` | Sensores | 100 peticiones cada 10 s |
| `demo-lab` | Demostración de la cuota | 3 peticiones cada 10 s |

Son credenciales de laboratorio. Ninguna se usa fuera de este proyecto.

## Uso

**1. Pedir un token.** Caduca a los 5 minutos; si una petición devuelve 401, hay que pedir otro.

```bash
TOKEN=$(curl -s http://localhost:8000/auth/token -H "Content-Type: application/json" \
  -d '{"usuario":"encargado","password":"lab"}' | sed 's/.*"access_token":"\([^"]*\)".*/\1/')
```

**2. Simular una avería** (tres lecturas seguidas por encima del umbral)

```bash
docker compose run --rm -T sensores --bomba bomba-01 --averia
```

**3. Consultar las alertas** y quedarse con la última

```bash
curl -s http://localhost:8000/api/v1/alertas -H "X-API-Key: panel-lab" -H "Authorization: Bearer $TOKEN"

ALERTA=$(curl -s http://localhost:8000/api/v1/alertas -H "X-API-Key: panel-lab" \
  -H "Authorization: Bearer $TOKEN" | sed 's/.*"id":"\([^"]*\)".*/\1/')
```

**4. Solicitar la revisión.** Repetir la petición con la misma `Idempotency-Key` no crea otra orden.

```bash
curl -si http://localhost:8000/api/v1/ordenes \
  -H "X-API-Key: panel-lab" -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -H "Idempotency-Key: revision-1" \
  -d "{\"alertaId\":\"$ALERTA\",\"desde\":\"2027-01-08T09:00:00+01:00\",\"hasta\":\"2027-01-08T11:00:00+01:00\"}"
```

**5. Seguir la alerta y su orden**

```bash
curl -s "http://localhost:8000/api/v1/alertas/$ALERTA/seguimiento" \
  -H "X-API-Key: panel-lab" -H "Authorization: Bearer $TOKEN"
```

## Pruebas

Contrato, integración y extremo a extremo, con el sistema arrancado:

```bash
docker compose run --rm -T pruebas
```

Unitarias, servicio a servicio, porque todos tienen un paquete llamado `app`:

```bash
docker compose run --rm -T --no-deps pruebas \
  sh -c 'for s in libs/comun servicios/*/; do (cd "$s" && python -m pytest -q tests) || exit 1; done'
```

La integración continua ejecuta ambas en cada solicitud de integración. Estrategia e informe: [docs/pruebas.md](docs/pruebas.md).

## Operación

**Ver registros**

```bash
docker compose logs --tail 20 ordenes ordenes-worker
```

**Seguir una petición por todos los servicios.** El gateway devuelve su identificador en la cabecera `X-Correlation-Id`.

```bash
docker compose logs --no-log-prefix | grep IDENTIFICADOR
```

**Revisar mensajes fallidos.** Quedan en las colas que terminan en `.muertos`, en el panel de RabbitMQ.

**Provocar fallos.** El guion completo está en [docs/demo.md](docs/demo.md).

```bash
docker compose stop agenda      # la orden libera la pieza y queda en COMPENSANDO
docker compose start agenda     # la orden pasa sola a CANCELADA

docker compose exec -T catalogo-legado sh -c 'echo lento > modo'     # también: caido
docker compose exec -T catalogo-legado sh -c 'echo normal > modo'
```

**Devolver la v1 de repuestos al catálogo legado**

```bash
MIGRADO_REPUESTOS=0 docker compose up -d --wait gateway
```

**Parar**

```bash
docker compose down        # conserva los datos
docker compose down -v     # borra también datos, colas y certificados
```

## Configuración

Todo se configura con variables de entorno. Los valores por defecto sirven para el laboratorio; para cambiarlos, copiar `.env.example` como `.env`.

| Variable | Para qué | Por defecto |
|---|---|---|
| `PG_PASS` | Administrador de PostgreSQL | `lab` |
| `MONITORIZACION_PASS`, `ORDENES_PASS`, `ALMACEN_PASS`, `AGENDA_PASS` | Usuario de base de datos de cada servicio | `lab` |
| `RABBITMQ_PASS`, `KC_PASS` | Administradores de RabbitMQ y Keycloak | `lab` |
| `ORDENES_SECRETO`, `SENSORES_SECRETO` | Clientes de Keycloak | `lab` |
| `FIRMA_EVENTOS`, `FIRMA_WEBHOOK` | Claves HMAC de eventos y webhook | `lab-eventos`, `lab-webhook` |
| `MIGRADO_REPUESTOS` | `1`: la v1 de repuestos sale de Almacén. `0`: sale del legado | `1` |
| `SAGA_PAUSA_MS` | Pausa entre pasos del proceso, para demostrar fallos | `0` |

Las contraseñas de PostgreSQL y RabbitMQ se fijan en el primer arranque. Para cambiarlas después hay que borrar los volúmenes con `docker compose down -v`.

## Estructura y documentación

```text
contratos/    OpenAPI, AsyncAPI, XML-RPC y contratos de los consumidores
docker/       Dockerfile común
docs/         arquitectura, ADR, amenazas, versionado, pruebas y guion de demostración
infra/        certificados, esquemas de PostgreSQL y realm de Keycloak
libs/comun/   piezas técnicas compartidas: registros, seguridad, mensajería, resiliencia
servicios/    gateway, servicios de dominio, adaptador y notificador
simulados/    catálogo legado, sistema de la cooperativa y sensores
tests/        contrato, integración y extremo a extremo
```

## Equipo

| Persona | Responsabilidad principal | Servicios |
|---|---|---|
| Hugo García San Pedro | Arquitectura e integración | Órdenes y Monitorización |
| Omar Razzouki Rodríguez | Seguridad y gateway | Monitorización y Agenda |
| Javier Román González | Dominio y evolución | Órdenes y Almacén |
| Eloy Ruiz Campo | Calidad y operación | Almacén y Agenda |

## Procedencia, licencias y uso de IA

Varias piezas adaptan las prácticas 2 a 7 de la asignatura, que incluían código de partida del profesorado: citas (P2), catálogo XML-RPC (P3), reservas y saga (P4), evaluación de lecturas (P5), paso de v2 a v1 (P6) y seguridad (P7).

Se ha usado Claude, de Anthropic, para proponer la estructura del repositorio y los borradores de `compose.yml`, de este README y de la saga de Órdenes. El equipo ha revisado, adaptado y probado ese material.

| Software de terceros | Licencia |
|---|---|
| PostgreSQL | PostgreSQL License |
| RabbitMQ | MPL 2.0 |
| Keycloak | Apache 2.0 |
| FastAPI, PyJWT, pytest, Schemathesis | MIT |
| Uvicorn, HTTPX, Pika | BSD de 3 cláusulas |
| Psycopg | LGPL 3.0 |
| prometheus-client | Apache 2.0 y BSD de 2 cláusulas |