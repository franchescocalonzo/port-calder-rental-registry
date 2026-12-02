#!/bin/sh
# Starts the backend: checks first, then wait for the database, migrate, seed, serve.
# The same script runs in Docker Compose and on the host (Render), so both behave the same.
set -e

# Returns success when DJANGO_DEBUG is one of 1, true, yes or on.
debug_is_on() {
    case "$(echo "${DJANGO_DEBUG:-false}" | tr '[:upper:]' '[:lower:]')" in
        1|true|yes|on) return 0 ;;
        *) return 1 ;;
    esac
}

# 1. Safety checks come first, so a bad configuration stops the start with a clear message
#    instead of failing halfway through a migration.
if ! python manage.py check; then
    python manage.py announce_startup --event check_failed || true
    exit 1
fi
if ! debug_is_on; then
    if ! python manage.py check --deploy --fail-level WARNING; then
        python manage.py announce_startup --event check_failed || true
        exit 1
    fi
fi
python manage.py announce_startup --event check_passed

# 2. Wait until the database accepts connections.
python manage.py wait_for_database

# 3. Create or update the tables.
python manage.py migrate --noinput
python manage.py announce_startup --event migrated

# 4. Load the seed data and the demo users. Both are safe to run again.
python manage.py seed_registry
python manage.py seed_demo_users

# 5. Serve. exec makes gunicorn the main process, so it receives the stop signal.
exec gunicorn config.wsgi:application -c gunicorn.conf.py
