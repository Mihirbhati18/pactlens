FROM node:24-slim AS site
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e ".[web]"
COPY data ./data
COPY --from=site /web/dist ./web/dist
# The app only writes to runs: saved AI answers and token counts.
RUN useradd --system app && mkdir runs && chown app runs
USER app
EXPOSE 8000
CMD ["sh", "-c", "exec python -m uvicorn --factory pactlens.web.api:create_app --host 0.0.0.0 --port ${PORT:-8000}"]
