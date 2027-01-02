# ADR 005. Pruebas de contrato y arranque local

**Estado** Propuesta

## Contexto

Órdenes ya tiene un contrato OpenAPI y ejemplos de uso. Todavía faltan servicios
para poder arrancar la plataforma completa. Queremos detectar un ejemplo
incorrecto cuando se revisa el contrato, antes de implementar el proveedor.

## Decisión

Usamos pytest en dos etapas. Primero comprobamos los contratos sin levantar
servicios. Después, cuando estén disponibles, probaremos las integraciones
reales y el recorrido desde el gateway con Docker Compose.

Para los contratos OpenAPI 3.1 de `contratos/openapi/` seguimos la convención
de `ordenes.v1.yaml`. La versión mayor del nombre corresponde a `info.version`,
por ejemplo, `v1` para `1.0.0`. Para cada cuerpo JSON de petición
o respuesta documentamos el esquema y al menos un ejemplo que podamos validar
en local. Las respuestas sin cuerpo, como un 204, no necesitan ejemplo.

En cada solicitud de integración hacia `main`, GitHub Actions ejecuta las
pruebas de contrato y conserva el XML de pytest y el resumen en Markdown.
Las reglas propias de cada API se comprueban en sus pruebas específicas.

## Alternativas

- **Esperar al arranque completo para validar los contratos.** Un fallo de
  PostgreSQL o de Keycloak impediría revisar un cambio que solo afecta al YAML.
- **Arrancar las dependencias a mano.** Cada equipo podría tener versiones,
  puertos y datos iniciales distintos. Con Compose compartimos la configuración
  y podemos repetir el arranque desde un clon limpio.

## Consecuencias

La primera etapa se puede ejecutar con Python y las dependencias de pruebas.
El informe identifica la revisión probada y los casos fallidos u omitidos.
En la segunda etapa necesitaremos datos aislados y sondas de salud fiables.

Un ejemplo válido solo demuestra que los datos encajan en el esquema.
Para comprobar que dos órdenes no reservan la última pieza a la vez habrá
que ejecutar ambas operaciones contra Almacén y verificar las existencias.
El [plan de pruebas](../pruebas.md) recoge estos casos y las compensaciones.
