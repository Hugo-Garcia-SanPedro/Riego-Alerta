import os
from itertools import permutations

import psycopg
import pytest
from psycopg import sql


SERVICIOS = ("monitorizacion", "ordenes", "almacen", "agenda")


@pytest.fixture
def conexion(usuario):
    clave = os.environ[f"{usuario.upper()}_PASS"]
    with psycopg.connect(
        host=os.environ["PGHOST"],
        dbname=os.environ["PGDATABASE"],
        user=usuario,
        password=clave,
        connect_timeout=5,
    ) as base:
        # Deshacemos los cambios aunque falle la prueba.
        with base.transaction(force_rollback=True):
            yield base


def crear_tabla(conexion, esquema):
    tabla = sql.Identifier(esquema, f"prueba_{conexion.info.backend_pid}")
    conexion.execute(sql.SQL("CREATE TABLE {} (id integer)").format(tabla))
    return tabla


@pytest.mark.parametrize("usuario", SERVICIOS)
def test_esquema_propio(conexion, usuario):
    identidad = conexion.execute("SELECT current_user, current_schema()").fetchone()
    assert identidad == (usuario, usuario)

    tabla = crear_tabla(conexion, usuario)
    conexion.execute(sql.SQL("INSERT INTO {} VALUES (1)").format(tabla))
    fila = conexion.execute(sql.SQL("SELECT id FROM {}").format(tabla)).fetchone()
    assert fila == (1,)


@pytest.mark.parametrize("usuario, esquema", list(permutations(SERVICIOS, 2)))
def test_esquema_ajeno(conexion, usuario, esquema):
    # Comprobamos el acceso incluso si el otro servicio aún no tiene tablas.
    acceso = conexion.execute(
        "SELECT has_schema_privilege(current_user, %s, 'USAGE')", (esquema,)
    ).fetchone()
    assert not acceso[0], f"{usuario} puede usar el esquema de {esquema}"

    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        crear_tabla(conexion, esquema)
