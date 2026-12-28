# The CDM package (cognitive diagnosis models) as a tool of the platform.
# Built from the repository root: docker compose build cdm
FROM rocker/r-ver:4.4.2

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*

ARG CRAN_SNAPSHOT=https://p3m.dev/cran/__linux__/noble/2026-11-02
RUN Rscript -e "options(repos = c(CRAN = '${CRAN_SNAPSHOT}')); install.packages(c('jsonlite', 'CDM'))" \
    && Rscript -e 'library(CDM)'

WORKDIR /tool
COPY tools/serve.py r/common.R tools/cdm/tool.json tools/cdm/din.R ./
USER nobody
ENV PYTHONUNBUFFERED=1
CMD ["python3", "serve.py"]
