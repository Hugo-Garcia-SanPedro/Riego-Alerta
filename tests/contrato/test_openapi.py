import json
from pathlib import Path

import pytest
import yaml
from openapi_schema_validator import OAS31Validator, oas31_format_checker
from openapi_spec_validator import OpenAPIV31SpecValidator


CARPETA = Path(__file__).resolve().parents[2] / "contratos" / "openapi"
CONTRATOS = sorted(
    ruta for ruta in CARPETA.iterdir() if ruta.suffix in {".yaml", ".yml", ".json"}
)
METODOS = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}


@pytest.fixture(scope="module", params=CONTRATOS, ids=lambda ruta: ruta.name)
def contrato(request):
    ruta = request.param
    texto = ruta.read_text(encoding="utf-8")
    datos = json.loads(texto) if ruta.suffix == ".json" else yaml.safe_load(texto)
    return ruta, datos


def test_version_y_estructura(contrato):
    ruta, datos = contrato
    OpenAPIV31SpecValidator(datos).validate()
    mayor = datos["info"]["version"].split(".")[0]
    assert mayor.isdigit() and ruta.stem.endswith(f".v{mayor}"), (
        f"{ruta.name} no coincide con la versión {datos['info']['version']}"
    )


def ejemplos_json(contenido):
    if "example" in contenido:
        yield contenido["example"].read_value()

    # Algunos ejemplos se comparten entre varias operaciones.
    for _, ejemplo in contenido.get("examples", {}).items():
        if "value" in ejemplo:
            yield ejemplo["value"].read_value()


def comprobar_cuerpo(cuerpo, validador, origen):
    for tipo, contenido in cuerpo.get("content", {}).items():
        if tipo != "application/json" and not tipo.endswith("+json"):
            continue

        assert "schema" in contenido, f"{origen} sin esquema para {tipo}"
        ejemplos = list(ejemplos_json(contenido))
        assert ejemplos, f"{origen} sin ejemplos locales para {tipo}"
        esquema = validador.evolve(schema=contenido["schema"].read_value())
        for ejemplo in ejemplos:
            for error in esquema.iter_errors(ejemplo):
                pytest.fail(f"{origen} en {error.json_path}: {error.message}")


def test_ejemplos_json(contrato):
    _, datos = contrato
    documento = OpenAPIV31SpecValidator(datos).schema_path
    validador = OAS31Validator(datos, format_checker=oas31_format_checker)

    for ruta, operaciones in documento["paths"].items():
        for metodo, operacion in operaciones.items():
            if metodo not in METODOS:
                continue

            origen = f"{metodo.upper()} {ruta}"
            if "requestBody" in operacion:
                comprobar_cuerpo(operacion["requestBody"], validador, f"{origen} petición")

            for codigo, respuesta in operacion["responses"].items():
                comprobar_cuerpo(respuesta, validador, f"{origen} respuesta {codigo}")
