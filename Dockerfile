FROM python:3.12-slim

WORKDIR /app

# Install dependencies first so Docker caches this layer between code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Gunicorn binds to 0.0.0.0:$PORT automatically when PORT is set
ENV PORT=8000
CMD ["gunicorn", "app:app"]