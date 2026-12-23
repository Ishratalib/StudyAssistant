#!/bin/bash
set -e

MODEL="nomic-embed-text"

echo "Starting Ollama server..."
ollama serve > /tmp/ollama.log 2>&1 &

for i in $(seq 1 60); do
    if curl -fsS http://127.0.0.1:11434/ >/dev/null 2>&1; then
        echo "Ollama is ready."
        break
    fi
    if [ "$i" -eq 60 ]; then
        echo "ERROR: Ollama failed to start."
        cat /tmp/ollama.log
        exit 1
    fi
    sleep 2
done

echo "Checking/downloading model: $MODEL"
for attempt in 1 2 3; do
    if ollama pull "$MODEL"; then
        break
    fi
    if [ "$attempt" -eq 3 ]; then
        echo "ERROR: could not download $MODEL"
        exit 1
    fi
    echo "Download failed, retrying..."
    sleep 5
done
echo "Embedding model is ready."

echo "Warming up embedding model..."
curl -fsS http://127.0.0.1:11434/api/embed \
    -H "Content-Type: application/json" \
    -d "{\"model\":\"$MODEL\",\"input\":\"warm up\"}" \
    >/dev/null || echo "Warm-up skipped."

echo "Starting Study Assistant..."
exec streamlit run app.py \
    --server.port="${PORT:-8501}" \
    --server.address=0.0.0.0 \
    --server.headless=true