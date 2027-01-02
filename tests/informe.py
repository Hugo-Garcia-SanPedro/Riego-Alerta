import argparse
import os
import platform
import xml.etree.ElementTree as ET
from pathlib import Path


def generar_informe(archivo):
    suite = ET.parse(archivo).find("testsuite")
    if suite is None:
        raise ValueError("El XML no contiene los resultados de pytest")

    total = int(suite.attrib["tests"])
    fallidas = int(suite.attrib["failures"])
    errores = int(suite.attrib["errors"])
    omitidas = int(suite.attrib["skipped"])
    duracion = float(suite.attrib["time"])

    # Descontamos también los errores al preparar o cerrar una prueba.
    superadas = total - fallidas - errores - omitidas
    revision = os.getenv("GITHUB_SHA", "ejecución local")
    lineas = [
        "## Pruebas de contrato",
        "",
        f"RiegoAlerta · {revision} · Python {platform.python_version()}",
        "",
        "| Total | Superadas | Fallidas | Errores | Omitidas | Duración |",
        "|---:|---:|---:|---:|---:|---:|",
        f"| {total} | {superadas} | {fallidas} | {errores} | {omitidas} | {duracion:.2f} s |",
    ]

    # Mostramos los casos afectados y dejamos el detalle en el XML.
    estados = [("failure", "Fallidas"), ("error", "Errores"), ("skipped", "Omitidas")]
    for etiqueta, titulo in estados:
        casos = suite.findall(f"testcase[{etiqueta}]")
        if casos:
            lineas.extend(["", f"### {titulo}", ""])
            for caso in casos:
                lineas.append(f"    {caso.attrib['classname']}.{caso.attrib['name']}")

    archivo.with_suffix(".md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    if total == omitidas:
        raise SystemExit("No se ejecutó ninguna prueba de contrato")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Resume el informe JUnit de pytest")
    parser.add_argument("archivo", type=Path)
    generar_informe(parser.parse_args().archivo)
