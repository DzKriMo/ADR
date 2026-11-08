FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY docs/approved_catalogue.sha256 ./docs/approved_catalogue.sha256
COPY experiments ./experiments
RUN pip install --no-cache-dir . && useradd -m adr
USER adr
