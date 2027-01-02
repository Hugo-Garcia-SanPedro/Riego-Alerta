FROM python:3.12-slim

# Compose indica qué servicio o carpeta de pruebas vamos a preparar.
ARG RUTA
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# El proceso necesita escribir el latido en su carpeta de trabajo.
RUN useradd --create-home --home-dir /app --uid 1000 riego
WORKDIR /app

# Reutilizamos las dependencias si solo cambia el código.
COPY ${RUTA}/requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY ${RUTA}/ ./

USER 1000
CMD ["python", "-m", "app.main"]
