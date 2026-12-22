FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e .
COPY data ./data
CMD ["python", "-m", "pactlens.benchmark.score"]
