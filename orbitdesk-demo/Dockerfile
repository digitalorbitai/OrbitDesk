FROM python:3.12-slim
WORKDIR /app
COPY app.py ./
RUN useradd --create-home --uid 10001 appuser && mkdir -p /data && chown appuser:appuser /data
USER appuser
ENV HOST=0.0.0.0 PORT=8091 DATABASE_PATH=/data/orbitdesk_demo.db PYTHONUNBUFFERED=1
EXPOSE 8091
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8091/healthz', timeout=4)"
CMD ["python3", "app.py"]
