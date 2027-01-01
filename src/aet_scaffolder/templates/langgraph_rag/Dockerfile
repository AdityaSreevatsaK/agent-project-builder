# Development-only reference image. Do not expose this unauthenticated API publicly.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    AET_PROVIDER=mock
WORKDIR /srv/app
COPY . .
RUN python -m pip install . && \
    useradd --uid 10001 --create-home appuser && \
    chown -R appuser:appuser /srv/app
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=4s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
