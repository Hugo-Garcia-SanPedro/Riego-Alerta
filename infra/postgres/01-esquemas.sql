\getenv monitorizacion MONITORIZACION_PASS
\getenv ordenes ORDENES_PASS
\getenv almacen ALMACEN_PASS
\getenv agenda AGENDA_PASS

CREATE EXTENSION btree_gist;                 -- para que PostgreSQL impida citas solapadas

CREATE ROLE monitorizacion LOGIN PASSWORD :'monitorizacion';
CREATE ROLE ordenes        LOGIN PASSWORD :'ordenes';
CREATE ROLE almacen        LOGIN PASSWORD :'almacen';
CREATE ROLE agenda         LOGIN PASSWORD :'agenda';

CREATE SCHEMA AUTHORIZATION monitorizacion;  -- cada esquema se llama como su usuario y es solo suyo
CREATE SCHEMA AUTHORIZATION ordenes;
CREATE SCHEMA AUTHORIZATION almacen;
CREATE SCHEMA AUTHORIZATION agenda;