FROM node:22.23.4-bookworm-slim@sha256:5ec23b7c622b00547753bc6ffd78085dd868a68aeb41c8e0a1418f033e13d96d AS web
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/index.html frontend/tsconfig*.json frontend/vite.config.ts ./
COPY frontend/src ./src
RUN npm run build

FROM python:3.13.18-slim-bookworm@sha256:a5a7017efc5969e00ae2b91c8eb0631049a569652aa4ffc4501769049ae45c72
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_MEDIA_ROOT=/var/data/media
WORKDIR /app
COPY backend/requirements*.txt ./
RUN python -m pip install --no-cache-dir --require-hashes -r requirements-beta.txt \
    && useradd --create-home app \
    && chown app:app /app
COPY --chown=app:app backend/ ./
COPY --from=web --chown=app:app /frontend/dist/ ./web/
COPY deploy/beta-start.sh /usr/local/bin/iron-book-beta
EXPOSE 10000
CMD ["/bin/sh", "/usr/local/bin/iron-book-beta"]
