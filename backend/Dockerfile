FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8000

WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY . .

# Root olmayan kullanıcı. docker-compose ./backend klasörünü bağladığında dosyalar okunabilir
# kalır; PYTHONDONTWRITEBYTECODE sayesinde konteyner klasöre yazmaya çalışmaz.
RUN useradd --create-home --uid 10001 getin
USER getin

EXPOSE 8000

# Production (Render): önce migration'lar, sonra API. Render portu $PORT ile verir.
# docker-compose.yml geliştirmede bu komutu --reload ile değiştirir.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
