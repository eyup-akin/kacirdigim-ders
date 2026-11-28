#!/usr/bin/env bash
# Yerel GPU Whisper'ı 127.0.0.1:8011'de başlatır. pip ile gelen CUDA kütüphanelerini yola ekler.
cd "$(dirname "$0")"
SP=$(.venv/bin/python -c "import site;print(site.getsitepackages()[0])")
export LD_LIBRARY_PATH="$SP/nvidia/cublas/lib:$SP/nvidia/cudnn/lib:${LD_LIBRARY_PATH:-}"
exec .venv/bin/uvicorn sunucu:app --host 127.0.0.1 --port 8011
