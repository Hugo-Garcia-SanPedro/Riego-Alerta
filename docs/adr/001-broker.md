# ADR 001. Broker de mensajes

**Estado** Propuesta

## Contexto

Monitorización debe seguir aceptando lecturas aunque Órdenes esté parado. El aviso
a la cooperativa tampoco debe bloquear una orden. Necesitamos entregar pocos
eventos, reintentarlos y apartar los que no se puedan procesar. Todo debe
ejecutarse en local.

## Decisión

Usamos RabbitMQ con un exchange de tipo topic y una cola duradera por consumidor.
El consumidor confirma cada mensaje después de guardar su efecto. Los mensajes que
agotan los reintentos pasan a una cola terminada en `.muertos`.

## Alternativas

- **Llamadas HTTP directas.** Son más sencillas, pero si Órdenes está caído,
  Monitorización tendría que guardar y reintentar la alerta.
- **Kafka.** Conserva el historial y permite releerlo, algo útil con mucho volumen.
  Aquí no lo necesitamos, y los reintentos y mensajes fallidos exigirían más código.
- **Redis Streams.** Es ligero, pero tendríamos que implementar la cola de muertos.
- **Tabla compartida en PostgreSQL.** Evita otro componente, pero acopla los
  servicios a unos mismos datos.
- **Bus propio.** Tendríamos que resolver la persistencia y las confirmaciones.

## Consecuencias

El panel de RabbitMQ permite revisar las colas durante la defensa. A cambio, hay un
componente más que operar y, si se detiene, los eventos no avanzan.

Un mensaje puede entregarse más de una vez, así que los consumidores descartan los
repetidos por `eventoId`.

Queda un riesgo: Monitorización podría guardar la alerta y caer antes de publicarla.
Órdenes puede consultarla por la API al crear la orden. En T19 decidiremos si hace
falta guardar también los eventos pendientes en Monitorización.