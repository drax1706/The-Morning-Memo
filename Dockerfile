FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx supervisor \
    && rm -rf /var/lib/apt/lists/* \
    && addgroup --system app \
    && adduser --system --ingroup app app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN mkdir -p /app/run/nginx/cache /app/run/nginx/client_temp /app/run/nginx/proxy_temp \
        /app/run/nginx/fastcgi_temp /app/run/nginx/uwsgi_temp /app/run/nginx/scgi_temp \
    && chown -R app:app /app

USER app
EXPOSE 1337

STOPSIGNAL SIGTERM
CMD ["/usr/bin/supervisord", "-c", "/app/supervisord.conf"]
