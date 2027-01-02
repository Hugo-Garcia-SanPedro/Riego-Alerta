from pathlib import Path

import pytest
import yaml


RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def servicios():
    texto = (RAIZ / "compose.yml").read_text(encoding="utf-8")
    return yaml.safe_load(texto)["services"]


def test_imagen_de_pruebas(servicios):
    build = servicios["pruebas"]["build"]
    contexto = RAIZ / build["context"]
    assert (contexto / build["dockerfile"]).is_file()
    assert (contexto / build["args"]["RUTA"] / "requirements.txt").is_file()


def test_sondas_de_salud(servicios):
    for nombre, servicio in servicios.items():
        # Los certificados, los sensores y las pruebas terminan al acabar su tarea.
        if nombre in {"certs", "sensores", "pruebas"}:
            continue

        sonda = servicio.get("healthcheck", {})
        assert not sonda.get("disable"), f"Sonda desactivada en {nombre}"
        comando = sonda.get("test")
        assert comando and comando[0] != "NONE", f"Falta la sonda de {nombre}"


@pytest.mark.parametrize(
    "nombre",
    [
        "gateway", "monitorizacion", "ordenes", "ordenes-worker",
        "almacen", "agenda", "adaptador-catalogo", "notificador",
    ],
)
def test_espera_a_la_infraestructura(servicios, nombre):
    dependencias = servicios[nombre]["depends_on"]
    # Esperamos a que terminen los certificados y el resto esté listo.
    assert "certs" in servicios
    assert dependencias["certs"]["condition"] == "service_completed_successfully"
    for destino in ("postgres", "rabbitmq", "keycloak"):
        assert destino in servicios
        assert dependencias[destino]["condition"] == "service_healthy", destino


def test_servicios_internos_sin_puertos_publicados(servicios):
    for nombre, servicio in servicios.items():
        if nombre not in {"gateway", "keycloak", "rabbitmq"}:
            assert not servicio.get("ports"), f"{nombre} publica puertos en el equipo"


@pytest.mark.parametrize(
    "red, sistema, intermediario",
    [
        ("legado", "catalogo-legado", "adaptador-catalogo"),
        ("externa", "sistema-cooperativa", "notificador"),
    ],
)
def test_redes_de_los_sistemas_externos(servicios, red, sistema, intermediario):
    assert set(servicios[sistema]["networks"]) == {red}
    # Las pruebas necesitan llegar a los dos sistemas simulados.
    conectados = {
        nombre for nombre, servicio in servicios.items() if red in servicio.get("networks", [])
    }
    assert conectados == {sistema, intermediario, "pruebas"}
