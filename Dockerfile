# R with the KST packages, plus Python for the platform core.
FROM rocker/r-ver:4.4.2

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv git \
    && rm -rf /var/lib/apt/lists/*

# Packages come from a dated CRAN snapshot (Posit Package Manager), so every
# build gets the same versions. pks.assess needs pks >= 0.7-0 (predict.blim),
# published in March 2026; the base image's own snapshot is older.
ARG CRAN_SNAPSHOT=https://p3m.dev/cran/__linux__/noble/2026-11-02
RUN Rscript -e "options(repos = c(CRAN = '${CRAN_SNAPSHOT}')); install.packages(c('jsonlite', 'sets', 'relations', 'kst', 'pks', 'DAKS'))" \
    && Rscript -e 'for (p in c("jsonlite", "kst", "pks", "DAKS")) library(p, character.only = TRUE)' \
    && Rscript -e 'stopifnot(packageVersion("pks") >= "0.7.0")'

RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app
COPY pyproject.toml ./
COPY core ./core
COPY mcp-server ./mcp-server
# "python": Python KST packages (learning_spaces, installed from GitHub, hence git above)
# "web": Django and the PostgreSQL driver for the database and HTTP API (web/)
# "mcp": the MCP server (mcp-server/)
RUN pip install --no-cache-dir -e ".[dev,python,web,mcp]"

COPY . .

CMD ["pytest", "-q"]
