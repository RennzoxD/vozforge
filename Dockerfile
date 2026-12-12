# Imagen de producción ligera (solo motores en la nube + Edge TTS).
# Para modelos locales (Kokoro/Chatterbox) usa la instalación nativa con GPU.

FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    ENVIRONMENT=production \
    HOST=0.0.0.0 \
    PORT=8000 \
    OPEN_BROWSER=false

WORKDIR /srv/vozforge

# Dependencias primero: aprovecha la caché de capas de Docker
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
COPY web ./web

# Usuario sin privilegios (nunca correr como root)
RUN useradd --create-home --uid 1000 vozforge && mkdir -p data && chown -R vozforge:vozforge /srv/vozforge
USER vozforge

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
