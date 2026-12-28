# The platform: the core, the site, the literature service and the MCP server.
# The packages it analyses with are in containers of their own (tools/).
FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml ./
COPY core ./core
COPY mcp-server ./mcp-server
# "web": Django and the PostgreSQL driver for the database and HTTP API (web/)
# "mcp": the MCP server (mcp-server/)
RUN pip install --no-cache-dir -e ".[dev,web,mcp]"

COPY . .

CMD ["pytest", "-q"]
