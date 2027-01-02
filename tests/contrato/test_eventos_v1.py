from pathlib import Path

import pytest
import yaml
from openapi_schema_validator import OAS31Validator, oas31_format_checker


CONTRATOS = Path(__file__).resolve().parents[2] / "contratos"
EVENTOS = yaml.safe_load((CONTRATOS / "asyncapi" / "eventos.v1.yaml").read_text(encoding="utf-8"))
MENSAJES = EVENTOS["components"]["messages"]


def validador(esquema):
    # Los esquemas de los eventos usan JSON Schema, igual que los de OpenAPI 3.1.
    return OAS31Validator(EVENTOS, format_checker=oas31_format_checker).evolve(schema=esquema)


@pytest.mark.parametrize("nombre", MENSAJES)
def test_ejemplos(nombre):
    mensaje = MENSAJES[nombre]
    assert mensaje["examples"]
    for ejemplo in mensaje["examples"]:
        validador(mensaje["headers"]).validate(ejemplo["headers"])
        validador(mensaje["payload"]).validate(ejemplo["payload"])


@pytest.mark.parametrize("nombre", MENSAJES)
@pytest.mark.parametrize("campo", ["eventoId", "version", "correlacionId", "datos"])
def test_evento_incompleto(nombre, campo):
    evento = MENSAJES[nombre]["examples"][0]["payload"].copy()
    del evento[campo]
    assert not validador(MENSAJES[nombre]["payload"]).is_valid(evento)


@pytest.mark.parametrize("nombre", MENSAJES)
def test_campo_nuevo_compatible(nombre):
    evento = MENSAJES[nombre]["examples"][0]["payload"] | {"campoNuevo": "valor"}
    assert validador(MENSAJES[nombre]["payload"]).is_valid(evento)


def test_un_evento_no_vale_por_otro():
    orden = MENSAJES["OrdenConfirmada"]["examples"][0]["payload"]
    assert not validador(MENSAJES["AlertaDetectada"]["payload"]).is_valid(orden)


def test_la_alerta_coincide_con_la_api():
    # Órdenes debe obtener los mismos datos por el evento y por la consulta.
    ruta = CONTRATOS / "openapi" / "monitorizacion.v1.yaml"
    api = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    consulta = api["paths"]["/alertas/{alertaId}"]["get"]["responses"]["200"]
    alerta = consulta["content"]["application/json"]["example"]

    evento = MENSAJES["AlertaDetectada"]["examples"][0]["payload"]
    datos = evento["datos"].copy()
    assert alerta == {"id": datos.pop("alertaId"), "detectadaEn": evento["ocurridoEn"], **datos}