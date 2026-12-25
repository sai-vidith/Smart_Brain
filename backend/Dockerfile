# This image already has Chromium and everything it needs. Keep its version the same as in requirements.txt.
FROM mcr.microsoft.com/playwright/python:v1.66.1-noble

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
RUN mkdir data && chown pwuser data

# Chromium opens pages from strangers, so never run it as root.
USER pwuser
# One worker only: runs live in this process, so a second worker would not see them.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
