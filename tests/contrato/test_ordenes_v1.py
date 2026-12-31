from pathlib import Path

import pytest
import yaml
from openapi_schema_validator import OAS31Validator, oas31_format_checker
from openapi_spec_validator import OpenAPIV31SpecValidator


RUTA = Path(__file__).resolve().parents[2] / "contratos" / "openapi" / "ordenes.v1.yaml"


@pytest.fixture(scope="module")
def contrato():
    return yaml.safe_load(RUTA.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def validador(contrato):
    # Conservamos el documento completo para resolver las referencias a componentes.
    return OAS31Validator(contrato, format_checker=oas31_format_checker)


@pytest.fixture(scope="module")
def solicitud(contrato):
    crear = contrato["paths"]["/ordenes"]["post"]
    return crear["requestBody"]["content"]["application/json"]


def test_contrato_openapi(contrato):
    OpenAPIV31SpecValidator(contrato).validate()
    assert contrato["info"]["version"].startswith("1.")


@pytest.mark.parametrize(
    "metodo, ruta, codigos",
    [
        ("post", "/ordenes", {"202", "400", "401", "403", "404", "409", "422", "503"}),
        ("get", "/ordenes", {"200", "400", "401", "403"}),
        ("get", "/ordenes/{ordenId}", {"200", "400", "401", "403", "404"}),
    ],
)
def test_ejemplos_de_respuesta(contrato, validador, metodo, ruta, codigos):
    respuestas = contrato["paths"][ruta][metodo]["responses"]
    assert codigos <= respuestas.keys()

    for respuesta in respuestas.values():
        if "$ref" in respuesta:
            nombre = respuesta["$ref"].split("/")[-1]
            respuesta = contrato["components"]["responses"][nombre]

        contenido = respuesta["content"]["application/json"]
        validador.evolve(schema=contenido["schema"]).validate(contenido["example"])
        for cabecera in respuesta.get("headers", {}).values():
            validador.evolve(schema=cabecera["schema"]).validate(cabecera["example"])


def test_ejemplo_de_creacion(contrato, validador, solicitud):
    validador.evolve(schema=solicitud["schema"]).validate(solicitud["example"])

    respuesta = contrato["paths"]["/ordenes"]["post"]["responses"]["202"]
    orden = respuesta["content"]["application/json"]["example"]
    assert respuesta["headers"]["Location"]["example"] == f"/ordenes/{orden['id']}"
    for campo in ("alertaId", "desde", "hasta"):
        assert orden[campo] == solicitud["example"][campo]


@pytest.mark.parametrize(
    "ruta, nombre, ubicacion",
    [("/ordenes", "alertaId", "query"), ("/ordenes/{ordenId}", "ordenId", "path")],
)
def test_identificador_de_consulta(contrato, validador, ruta, nombre, ubicacion):
    parametros = contrato["paths"][ruta]["get"]["parameters"]
    parametro = next(p for p in parametros if p.get("name") == nombre)
    assert parametro["in"] == ubicacion
    assert parametro["required"] is True
    esquema = validador.evolve(schema=parametro["schema"])
    esquema.validate(parametro["example"])
    assert not esquema.is_valid("invalido")


def test_listado_con_una_orden(contrato, validador):
    # La lista vacía del ejemplo no comprueba el esquema de sus elementos.
    consulta = contrato["paths"]["/ordenes/{ordenId}"]["get"]["responses"]["200"]
    orden = consulta["content"]["application/json"]["example"]
    listado = contrato["paths"]["/ordenes"]["get"]["responses"]["200"]
    esquema = validador.evolve(schema=listado["content"]["application/json"]["schema"])
    esquema.validate([orden])
    assert not esquema.is_valid([{}])


@pytest.mark.parametrize(
    "cambio",
    [
        {"alertaId": "invalido"},
        {"desde": "fecha incorrecta"},
        {"hasta": None},
        {"estado": "CONFIRMADA"},
    ],
    ids=["uuid", "fecha", "fin-nulo", "campo-extra"],
)
def test_solicitud_invalida(solicitud, validador, cambio):
    datos = solicitud["example"] | cambio
    assert not validador.evolve(schema=solicitud["schema"]).is_valid(datos)


@pytest.mark.parametrize("campo", ["alertaId", "desde", "hasta"])
def test_solicitud_incompleta(solicitud, validador, campo):
    datos = solicitud["example"].copy()
    del datos[campo]
    assert not validador.evolve(schema=solicitud["schema"]).is_valid(datos)


@pytest.mark.parametrize(
    "longitud, valida", [(0, False), (1, True), (100, True), (101, False)]
)
def test_clave_de_idempotencia(contrato, validador, longitud, valida):
    parametros = contrato["paths"]["/ordenes"]["post"]["parameters"]
    clave = next(p for p in parametros if p.get("name") == "Idempotency-Key")
    assert clave["in"] == "header"
    assert clave["required"] is True
    esquema = validador.evolve(schema=clave["schema"])
    esquema.validate(clave["example"])
    assert esquema.is_valid("a" * longitud) == valida


def test_espera_si_monitorizacion_no_responde(contrato, validador):
    respuesta = contrato["paths"]["/ordenes"]["post"]["responses"]["503"]
    espera = respuesta["headers"]["Retry-After"]
    esquema = validador.evolve(schema=espera["schema"])
    assert not esquema.is_valid(0)
    assert esquema.is_valid(1)
