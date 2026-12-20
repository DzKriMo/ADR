FROM python:3.12-alpine

# Security hardening: run as unprivileged user with minimal runtime footprint
RUN addgroup -S adr && adduser -S -G adr adr \
    && mkdir -p /app /var/adr/files /var/log/adr /etc/adr \
    && chown -R adr:adr /app /var/adr /var/log/adr /etc/adr

WORKDIR /app
COPY node_server.py /app/node_server.py

USER adr

EXPOSE 8080 9090

HEALTHCHECK --interval=2s --timeout=2s --retries=10 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9090/control/health', timeout=1)"

ENTRYPOINT ["python", "-u", "/app/node_server.py"]
