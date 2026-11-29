FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

COPY pyproject.toml README.md ./
COPY roborock_mcp ./roborock_mcp

RUN pip install --upgrade pip && pip install .

EXPOSE 8000

ENV MCP_TRANSPORT=http \
    MCP_HOST=0.0.0.0 \
    MCP_PORT=8000

CMD ["roborock-mcp", "serve", "--transport", "http"]