FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY data/ ./data/
COPY research/ ./research/
COPY scripts/ ./scripts/
COPY tests/ ./tests/
COPY run_server.py README.md ./

ENV PYTHONPATH=/app/src
ENV NAIJASME_HOST=0.0.0.0
ENV NAIJASME_PORT=8000

EXPOSE 8000

CMD ["python", "run_server.py"]
