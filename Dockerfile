FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev curl && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY nimbus ./nimbus
COPY conf ./conf
COPY prompts ./prompts
COPY tests ./tests

CMD ["uvicorn", "nimbus.api.agent:app", "--host", "0.0.0.0", "--port", "8000"]