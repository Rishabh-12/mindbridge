FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8080

WORKDIR /app
COPY --chown=10001:10001 server.py ibm_adapter.py index.html app.js styles.css improvements.css ./
COPY --chown=10001:10001 knowledge/ ./knowledge/

USER 10001:10001
EXPOSE 8080
CMD ["python", "server.py"]
