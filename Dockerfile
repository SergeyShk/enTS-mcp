FROM python:3.13-slim AS build

RUN pip install --no-cache-dir uv==0.14.0

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    ENTS_DATA_DIR=/opt/ents-mcp/data

WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE.txt ./
COPY ents_mcp ./ents_mcp
RUN uv sync --locked --no-default-groups --no-editable \
    && /app/.venv/bin/ents-mcp download

# Only the environment and the dictionary get into the image: uv and the sources stay in the build stage
FROM python:3.13-slim

COPY --from=build /app/.venv /app/.venv
COPY --from=build /opt/ents-mcp/data /opt/ents-mcp/data

# The licenses of the server, enTS with its dictionaries, the dictionary of enMorph and the models of enMorph and enSyntax
LABEL io.modelcontextprotocol.server.name="io.github.SergeyShk/ents-mcp" \
      org.opencontainers.image.source="https://github.com/SergeyShk/enTS-mcp" \
      org.opencontainers.image.description="MCP server for enTS: statistics of English texts as tools for LLM agents" \
      org.opencontainers.image.licenses="MIT AND BSD-2-Clause AND CC-BY-3.0 AND CC-BY-SA-4.0"

# On 0.0.0.0 fastmcp checks Host only when a list is set: an empty one leaves the local addresses
ENV PATH="/app/.venv/bin:$PATH" \
    ENTS_DATA_DIR=/opt/ents-mcp/data \
    FASTMCP_HTTP_ALLOWED_HOSTS=[] \
    MPLCONFIGDIR=/tmp/matplotlib
USER nobody
EXPOSE 8000
CMD ["ents-mcp", "--transport", "http", "--host", "0.0.0.0", "--port", "8000"]
