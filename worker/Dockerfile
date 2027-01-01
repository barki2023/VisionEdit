# Build against the CUDA development image because FlashAttention may need nvcc.
# The host must have a compatible NVIDIA driver and NVIDIA Container Toolkit.
FROM pytorch/pytorch:2.4.1-cuda12.1-cudnn9-devel

ENV PYTHONUNBUFFERED=1 \
    WAN_DIR=/opt/Wan2.2 \
    MODEL_DIR=/models/Wan2.2-TI2V-5B \
    OUTPUT_DIR=/data/outputs \
    INPUT_DIR=/data/inputs \
    MAX_JOBS=2

WORKDIR /opt
RUN apt-get update && apt-get install -y --no-install-recommends \
    git ffmpeg build-essential ninja-build \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 https://github.com/Wan-Video/Wan2.2.git /opt/Wan2.2
WORKDIR /opt/Wan2.2

# Install Wan's dependencies first, following the upstream guidance to install
# FlashAttention separately and last.
RUN grep -v -E '^flash_attn([<=>].*)?$' requirements.txt > /tmp/wan-requirements.txt \
    && pip install --no-cache-dir -r /tmp/wan-requirements.txt \
    && pip install --no-cache-dir packaging ninja \
    && pip install --no-cache-dir --no-build-isolation flash-attn

WORKDIR /app
COPY app.py /app/app.py
COPY download_model.py /app/download_model.py
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

RUN mkdir -p /models /data/outputs /data/inputs
EXPOSE 7860
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"]
