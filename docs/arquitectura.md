# Arquitectura de RiegoAlerta

## Contexto

```mermaid
flowchart LR
    E["Encargado y usuarios de consulta"] -->|"alertas y revisiones"| R["RiegoAlerta"]
    S["Sensores de las bombas"] -->|"lecturas de vibración"| R
    R -->|"XML-RPC"| L["Catálogo antiguo de repuestos"]
    R -->|"webhook firmado"| C["Sistema de la cooperativa"]
```

| Actor | Qué hace |
|---|---|
| Encargado | Consulta alertas y solicita revisiones |
| Usuario de consulta | Solo consulta |
| Sensor | Envía lecturas de una bomba |
| Catálogo antiguo | Sistema heredado con datos de repuestos |
| Sistema de la cooperativa | Recibe el aviso de una orden confirmada |

## Contenedores

```mermaid
flowchart LR
    X["Clientes y sensores"] -->|"HTTP 8000"| G["Gateway"]
    G --> K["Keycloak"]
    G --> M["Monitorización"]
    G --> O["Órdenes: API"]
    G -->|"mTLS"| A["Almacén"]
    G --> AD["Adaptador del catálogo"]
    O -->|"si no conoce la alerta"| M
    W["Órdenes: worker"] --> AD
    W -->|"mTLS"| A
    W --> AG["Agenda"]
    M -->|"alerta detectada"| Q[("RabbitMQ")]
    Q --> W
    W -->|"orden confirmada"| Q
    Q --> N["Notificador"]
    AD -->|"XML-RPC"| L["Catálogo antiguo"]
    N -->|"webhook firmado"| C["Sistema de la cooperativa"]
```

Órdenes es un solo servicio con dos procesos: la API responde a las peticiones y
el worker ejecuta la saga. Comparten código y esquema. Cada servicio de dominio
usa su propio esquema y usuario de PostgreSQL. Los servicios que validan tokens
obtienen las claves públicas de Keycloak.

## Propietario de cada dato

| Dato | Propietario | Cómo lo obtienen los demás |
|---|---|---|
| Bombas, umbrales y lecturas | Monitorización | No se comparten directamente |
| Alertas | Monitorización | API o evento. Órdenes guarda una copia |
| Órdenes, pasos y eventos pendientes | Órdenes | API |
| Existencias y reservas | Almacén | API con mTLS |
| Ficha de repuestos | Catálogo antiguo; Almacén tras la migración | Adaptador o API de Almacén |
| Técnicos y citas | Agenda | API |
| Usuarios y roles | Keycloak | Token firmado |

## Por qué estos límites

- **Monitorización y Órdenes:** las lecturas deben seguir entrando aunque
  Órdenes esté parado. Por eso la alerta viaja como evento.
- **Almacén y Agenda:** protegen recursos distintos. Uno evita reservar dos veces
  la última unidad y el otro evita citas solapadas.
- **Adaptador:** solo él conoce XML-RPC y los códigos antiguos. Si el catálogo
  cambia, el dominio no se modifica.

El coste es que no hay una transacción única para reservar pieza y cita. Órdenes
coordina los pasos y los deshace si alguno falla.

## Redes

| Red | Quién está | Motivo |
|---|---|---|
| `default` | Gateway, servicios, PostgreSQL, RabbitMQ y Keycloak | Comunicación interna |
| `legado` | Adaptador y catálogo antiguo | Aislar el sistema heredado |
| `externa` | Notificador y sistema de la cooperativa | Aislar al actor externo |

El contenedor de pruebas se conecta a las tres. Para los clientes, la única
entrada es el gateway (8000). Keycloak (8080) y RabbitMQ (15672) solo publican
sus consolas en el equipo local.

**Límite conocido:** el simulador de sensores usa la red `default` y podría
saltarse el gateway. Por eso cada servicio debe verificar también el token.