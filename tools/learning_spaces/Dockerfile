# The Python package learning_spaces as a tool of the platform.
# Built from the repository root: docker compose build learning-spaces
FROM python:3.12-slim

# git: learning_spaces is installed from GitHub
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

WORKDIR /tool
COPY tools/learning_spaces/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && python3 -c "import learning_spaces.kst"

COPY tools/serve.py tools/learning_spaces/ ./
USER nobody
ENV PYTHONUNBUFFERED=1
CMD ["python3", "serve.py"]
