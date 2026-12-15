# How the app is packaged. GitHub Actions builds this image and Cloud Run runs it.

# Start from a small official Python image
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Install the libraries first (this layer is cached when only the code changes)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the code and the web page
COPY *.py .
COPY static ./static

# Start the web server. Cloud Run tells it which port to use ($PORT, normally 8080).
CMD exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}
