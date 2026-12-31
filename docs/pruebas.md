# Plan de pruebas de RiegoAlerta

Propuesta para H1. Los casos describen el comportamiento esperado. Aún no hay resultados de ejecución.

Una orden puede figurar como cancelada y seguir ocupando una pieza o una cita. Por eso contrastaremos su estado con las reservas de Almacén y las citas de Agenda mediante los contratos de cada servicio.

## Alcance por nivel

| Nivel | Dónde | Qué comprobaremos |
|---|---|---|
| Unitarias | `tests/` dentro de cada servicio y de `libs/comun` | Reglas de negocio, límites y transiciones de estado sin depender de la red. |
| Contrato | `tests/` en la raíz | Ejemplos y esquemas versionados, respuestas de los proveedores y expectativas de los consumidores. |
| Integración | `tests/` en la raíz | Transacciones reales en PostgreSQL, entrega de eventos en RabbitMQ, identidad, adaptador XML-RPC y webhook local. |
| Extremo a extremo | `tests/` en la raíz | Recorrido de un cliente desde el gateway hasta el resultado de la intervención, incluidos los fallos parciales. |

Usaremos pytest. Las unitarias se ejecutarán por separado porque varios servicios tendrán un paquete llamado `app`. Las pruebas de concurrencia usarán conexiones independientes a PostgreSQL y un inicio sincronizado para que las dos operaciones compitan por el mismo recurso.

## Contratos antes de implementar (C1)

Para cada API y canal revisaremos en Git que su contrato preceda al código que lo implementa. Comprobaremos las referencias y los ejemplos contra sus esquemas. Cuando exista el proveedor, repetiremos los ejemplos contra él con datos de prueba conocidos.

En la API interna de [Órdenes v1](../contratos/openapi/ordenes.v1.yaml) probaremos `POST /ordenes`, `GET /ordenes/{ordenId}` y `GET /ordenes?alertaId=…`. Partiremos de una alerta abierta sin orden activa, salvo que el caso indique lo contrario.

| Caso | Resultado esperado |
|---|---|
| Crear una orden con una franja válida y una `Idempotency-Key` de 1 o 100 caracteres | `202` y una cabecera `Location` que permita consultar la misma orden por su identificador. |
| Omitir la clave, enviarla vacía o con 101 caracteres, usar un UUID inválido o pedir una franja de duración cero o negativa | `400` y ninguna orden creada. |
| Repetir la misma petición y clave, incluso en paralelo, con pieza y técnico disponibles | Las respuestas identifican la misma orden. Al confirmarse hay exactamente una reserva y una cita (E5). |
| Reutilizar la clave cambiando la franja | `422` y la orden original sin cambios en su franja. |
| Usar otra clave para una alerta con orden activa | `409` y ninguna orden adicional. |
| Consultar una orden inexistente o solicitar una revisión de una alerta inexistente | `404` en ambos casos. |
| Listar las órdenes de una alerta | `200` con `[]` si no hay órdenes. Si hay varias, aparecerán de la más antigua a la más reciente. |
| Monitorización no responde y Órdenes desconoce la alerta | `503` con `Retry-After` de al menos un segundo. |

Un `202` solo acredita la aceptación. Consultaremos el estado con un plazo máximo y registraremos el último estado observado si se agota. Una espera fija podría ocultar una transición incorrecta o fallar en una máquina más lenta.

## Primer recorrido integrado (H2)

Desde un clon limpio, `docker compose up --build --wait` deberá dejar sanos los servicios necesarios sin crear archivos a mano (E1, C10 y C12). Comprobaremos las sondas HTTP, los latidos de los procesos sin HTTP y la finalización correcta de la generación de certificados.

Con una bomba sin lecturas previas, enviaremos lecturas autenticadas por el gateway. Las dos primeras por encima del umbral no deben generar alerta. La tercera debe generar una sola, que llegará a Órdenes por RabbitMQ. Una cuarta consecutiva no debe duplicarla. En otra prueba intercalaremos una lectura igual al umbral entre la segunda y la tercera para comprobar que se reinicia la cuenta.

## Reservas y recuperación (H3)

Los siguientes casos concretan las reglas de negocio. Las peticiones y respuestas de Almacén y Agenda se ajustarán a sus contratos cuando estén versionados.

| Situación | Comprobación |
|---|---|
| Dos órdenes compiten por la última unidad | Solo una obtiene la pieza. Quedan cero unidades disponibles. Liberar dos veces la reserva devuelve una sola unidad. |
| Dos órdenes compiten por un único técnico libre en franjas solapadas | Solo una obtiene cita. Tras cancelarla, la franja vuelve a estar disponible. Probaremos también franjas idénticas y contiguas según los límites acordados en el contrato. |
| No hay existencias | La orden termina `CANCELADA` sin solicitar cita. |
| No hay técnico disponible tras reservar | Se libera la pieza, se recuperan las existencias iniciales y la orden termina `CANCELADA` sin cita. |
| Agenda cae tras reservar la pieza (E3) | Mientras queden acciones por deshacer, la orden estará `COMPENSANDO`. Tras recuperar Agenda verificaremos `CANCELADA`, `pendienteDeDeshacer` vacío y ningún recurso retenido. |
| Se pierde la respuesta después de guardar una reserva o cita | Se consulta por orden antes de repetir o deshacer la operación. El resultado final debe coincidir con los recursos activos, sin duplicados. |
| Falla el aviso a la cooperativa | La orden sigue `CONFIRMADA` con su pieza y cita. Solo se reintenta el aviso. |

## Comprobaciones para la defensa

| Escenario | Capacidades | Evidencia esperada |
|---|---|---|
| E1 | C10, C12 | Arranque local de H2, estado de los contenedores y métricas de peticiones, errores y latencia antes y después del recorrido. |
| E2 | C3, C4, C6, C10 | Orden confirmada desde el gateway, seguimiento con alerta y orden, y el mismo identificador de `X-Correlation-Id` en los registros estructurados de al menos tres servicios y en los eventos del recorrido. |
| E3 | C6, C8 | Existencias iniciales recuperadas y ninguna cita pendiente tras la caída y recuperación de Agenda. |
| E4 | C4, C8 | Con el catálogo XML-RPC lento o caído, la orden espera sin reservar. Comprobaremos el límite de espera, los reintentos con espera creciente y aleatoria, la apertura del circuito y el código de respuesta degradada. Mediremos cuánto tarda en recuperarse. |
| E5 | C8 | Mismo identificador y un solo efecto al repetir el alta con la misma clave. |
| E6 | C5 | Un evento duplicado produce un único efecto. Un mensaje imposible de procesar agota los reintentos con espera creciente y se puede inspeccionar en la cola `.muertos`. |
| E7 | C3, C7 | Esperamos `401` si falta el token, está manipulado o caducado, usa `none` u otro algoritmo no permitido, o falla el emisor o la audiencia. Esperamos `403` si el rol de consulta intenta crear y `429` al superar la cuota de la API Key. |
| E8 | C7 | Se rechazan eventos y avisos con firma alterada. Al repetir un mensaje válido distinguiremos la verificación de firma del control de duplicados y documentaremos el efecto observado. |
| E9 | C7 | Almacén acepta al cliente autorizado. Distinguiremos el rechazo de una autoridad desconocida del de un cliente con certificado de confianza sin permiso. |
| E10 | C1, C3, C9 | El consumidor v1 de repuestos sigue funcionando junto a v2 y al cambiar entre legado y Almacén. Comprobaremos la transformación, `Deprecation`, `Sunset` y que quitar un campo necesario rompe la prueba del consumidor. |
| E11 | C2, C11 | Cada usuario de PostgreSQL solo accede a su esquema de dominio. Ensayaremos un cambio de regla en un servicio con sus pruebas en menos de 15 minutos. |
| E12 | C11 | Ejecución reproducible de la batería e informe asociado al commit probado. |

## Integración continua e informe

En cada solicitud de integración ejecutaremos las pruebas disponibles para el hito. Empezaremos por los contratos y las unitarias. En H2 añadiremos el arranque limpio y el recorrido autenticado. En H3 incluiremos la compensación, los fallos y la convivencia de versiones. Usaremos el contenedor `pruebas` tanto en local como en integración continua.

Cada ejecución usará datos de laboratorio aislados. Restauraremos las dependencias tras cada fallo provocado, incluso si falla la prueba. Un error de arranque, una prueba fallida o la ausencia de pruebas previstas para el hito impedirá dar la ejecución por válida.

El informe recogerá el commit, el entorno, la duración, los casos superados, fallidos y omitidos con su motivo, y la cobertura por módulo de reservas, citas y compensaciones. Para los fallos guardaremos los tiempos, los intentos, el identificador de correlación y los estados finales, sin tokens ni claves. En H4 repetiremos la batería desde un clon limpio y revisaremos los casos sin cubrir.
