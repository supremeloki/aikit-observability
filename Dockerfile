# Dev container: runs the whole package suite the same way CI does.
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN python -m pip install --no-cache-dir pytest pytest-asyncio duckdb sqlglot
CMD ["make", "test"]
