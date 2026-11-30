#!/bin/sh
set -eu

export DJANGO_SETTINGS_MODULE=config.beta
umask 027

python manage.py migrate --noinput
python manage.py seed_beta_catalog
python manage.py collectstatic --noinput
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-10000}" --workers 1 --threads 4 --timeout 60
