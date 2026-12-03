#!/bin/sh
set -e

echo "Applying database migrations..."
alembic upgrade head

# SEED_DEMO=true loads the demo account, teammates, projects and tasks through the
# public API. The script skips anything that already exists, so this is safe on
# every restart. Left unset, the database stays empty.
if [ "$SEED_DEMO" = "true" ]; then
    echo "Seeding demo data..."
    uvicorn app.main:app --host 127.0.0.1 --port 8000 --log-level warning &
    api_pid=$!
    for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
        if python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2)" 2>/dev/null; then
            break
        fi
        sleep 1
    done
    python scripts/seed_demo.py --base-url http://127.0.0.1:8000
    kill "$api_pid"
    wait "$api_pid" 2>/dev/null || true
fi

echo "Starting API server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips="*" "$@"
