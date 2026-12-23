# Stage 1: Python dependencies
FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


# Stage 2: Application + Ollama
FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8501 \
    OLLAMA_HOST=127.0.0.1:11434 \
    OLLAMA_NUM_PARALLEL=1 \
    OLLAMA_MAX_LOADED_MODELS=1 \
    OLLAMA_KEEP_ALIVE=24h

WORKDIR /app

# Ollama pehle
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates zstd \
    && curl -fsSL https://ollama.com/install.sh | sh \
    && rm -rf /usr/local/lib/ollama/cuda_* \
              /usr/local/lib/ollama/rocm* \
              /usr/local/lib/ollama/vulkan* \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY --from=builder /install /usr/local

# Application files (code baad mein, taake code badalne par Ollama dobara na bane)
COPY .streamlit ./.streamlit
COPY app.py main.py retriever.py ./
COPY start.sh .
RUN sed -i 's/\r$//' start.sh && chmod +x start.sh

EXPOSE 8501
CMD ["./start.sh"]