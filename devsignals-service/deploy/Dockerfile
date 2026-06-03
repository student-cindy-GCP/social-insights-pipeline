FROM python:3.13.11-slim

WORKDIR /app

COPY pyproject.toml ./

COPY src/ ./src/

RUN pip install --no-cache-dir .

ENV LOG_FORMAT=JSON
ENV PYTHONUNBUFFERED=1

CMD ["python3", "src/devsignals/supervisor.py"]
