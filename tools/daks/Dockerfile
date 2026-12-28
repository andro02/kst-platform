# The R package DAKS as a tool of the platform.
# Built from the repository root: docker compose build daks
FROM rocker/r-ver:4.4.2

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*

# Packages come from a dated CRAN snapshot (Posit Package Manager), so every build gets
# the same versions.
ARG CRAN_SNAPSHOT=https://p3m.dev/cran/__linux__/noble/2026-11-02
RUN Rscript -e "options(repos = c(CRAN = '${CRAN_SNAPSHOT}')); install.packages(c('jsonlite', 'sets', 'DAKS'))" \
    && Rscript -e 'library(DAKS)'

WORKDIR /tool
COPY tools/serve.py tools/common.R tools/daks/ ./
USER nobody
ENV PYTHONUNBUFFERED=1
CMD ["python3", "serve.py"]
