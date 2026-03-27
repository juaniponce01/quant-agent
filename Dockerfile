FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml .
RUN pip install --no-cache-dir .

COPY . .
RUN pip install --no-cache-dir -e .

RUN mkdir -p data logs

CMD ["python", "-m", "quant_agent", "config/default.yaml"]
