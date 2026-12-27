FROM python:3.12-slim

RUN useradd --create-home --uid 10001 pulseflow
WORKDIR /app
COPY --chown=pulseflow:pulseflow . /app

USER pulseflow
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

EXPOSE 8420
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
  CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8420/api/health')"

CMD ["python3", "-m", "pulseflow", "server", "--host", "127.0.0.1", "--port", "8420"]
