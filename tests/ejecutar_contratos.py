import subprocess
import sys
from pathlib import Path


RAIZ = Path(__file__).resolve().parents[1]
XML = RAIZ / "informes" / "contratos.xml"
RESUMEN = XML.with_suffix(".md")


def main():
    # Evitamos mostrar resultados antiguos si pytest no llega a arrancar.
    XML.unlink(missing_ok=True)
    RESUMEN.unlink(missing_ok=True)

    pruebas = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-ra", "tests/contrato", f"--junitxml={XML}"],
        cwd=RAIZ,
    )
    if not XML.is_file():
        print("Pytest no ha generado el informe XML.", file=sys.stderr)
        return pruebas.returncode or 1

    # Generamos el resumen aunque falle alguna prueba.
    informe = subprocess.run([sys.executable, "tests/informe.py", str(XML)], cwd=RAIZ)
    if RESUMEN.is_file():
        print(f"Resumen en {RESUMEN}")
    return pruebas.returncode or informe.returncode


if __name__ == "__main__":
    sys.exit(main())
