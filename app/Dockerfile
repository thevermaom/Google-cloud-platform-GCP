# Dockerfile: how the app is packaged. GitHub Actions builds this image and Cloud Run runs it.
# (Docker comments must be on their own line, so each comment explains the line below it.)

# Start from a small official image that already has Python 3.12
FROM python:3.12-slim

# Don't write .pyc files, and print logs straight away (so they show up in Cloud Run logs)
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# Work inside the /app folder in the image
WORKDIR /app

# Copy the list of libraries first...
COPY requirements.txt .
# ...and install them. Docker caches this step, so it only re-runs when requirements.txt changes.
RUN pip install --no-cache-dir -r requirements.txt

# Copy all the Python files
COPY *.py .
# Copy the web page (HTML, CSS, JS)
COPY static ./static

# Start the web server. Cloud Run tells it which port to use in $PORT (normally 8080).
CMD exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}
