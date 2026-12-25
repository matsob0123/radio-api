FROM python:3.12-slim
LABEL org.opencontainers.image.title="Matsob Radio API" \
      org.opencontainers.image.source="https://github.com/matsob0123/radio-api" \
      org.opencontainers.image.version="1.1.0" \
      org.opencontainers.image.licenses="GPL-3.0-or-later"
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DATA_DIR=/data PORT=8080
WORKDIR /app
COPY server.py extensions.py entrypoint.py admin.html admin.js admin.css icon.png /app/
RUN mkdir -p /data
EXPOSE 8080 8443
STOPSIGNAL SIGTERM
CMD ["python", "/app/entrypoint.py"]
