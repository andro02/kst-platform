FROM python:3.12-slim
# RUN pip install --no-cache-dir <your packages, with versions>
WORKDIR /tool
COPY serve.py tool.json strict.py ./
USER nobody
ENV PYTHONUNBUFFERED=1
CMD ["python3", "serve.py"]
