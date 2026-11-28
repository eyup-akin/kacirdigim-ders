#!/bin/sh
# Volume boşsa demo verisini yerleştir, sonra API'yi başlat.
set -e
if [ ! -f /app/data/dersler.json ]; then cp -r /app/data-ilk/. /app/data/; fi
exec uvicorn backend.app:app --host 0.0.0.0 --port 8000
