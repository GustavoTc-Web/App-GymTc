#!/bin/sh
set -eu

if [ "$(id -u)" = 0 ]; then
    install -d -o app -g app "${DJANGO_MEDIA_ROOT:?}"
    exec setpriv --reuid=app --regid=app --init-groups /bin/sh "$0"
fi

export DJANGO_SETTINGS_MODULE=config.beta
umask 027

python manage.py migrate --noinput
python manage.py seed_beta_catalog
python manage.py collectstatic --noinput
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-10000}" --workers 1 --threads 4 --timeout 60
