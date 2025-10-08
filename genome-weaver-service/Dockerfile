# In /epoch_phase_1/genome-weaver-service/Dockerfile

FROM python:3.11-slim
WORKDIR /app

# Ensure curl and git are installed for deep dependency fetching
RUN apt-get update && apt-get install -y git curl && rm -rf /var/lib/apt/lists/*

# Install the heavy AI libraries. We install the necessary packages for Mistral/Llama
# Note: We group the dependencies for stability and install the latest compatible versions.
# The `accelerate` and `bitsandbytes` libraries are crucial for loading large models efficiently (quantization).
# We also include a necessary dependency for the large model tokenizers: `sentencepiece`.
RUN pip install --no-cache-dir \
    fastapi \
    "uvicorn[standard]" \
    httpx \
    "torch>=2.1.0" \
    "transformers[sentencepiece]>=4.41.2" \
    "accelerate>=0.24.1" \
    "huggingface-hub" \
    "bitsandbytes"

# Copy the main application code
COPY main.py /app/

# The service runs on port 8001 as defined by the user in the logs.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]