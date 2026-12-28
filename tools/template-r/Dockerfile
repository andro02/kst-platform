FROM rocker/r-ver:4.4.2
RUN apt-get update && apt-get install -y --no-install-recommends python3 && rm -rf /var/lib/apt/lists/*
RUN Rscript -e "install.packages(c('jsonlite'))"      # and your packages
WORKDIR /tool
COPY serve.py common.R tool.json strict.R ./
USER nobody
ENV PYTHONUNBUFFERED=1
CMD ["python3", "serve.py"]
