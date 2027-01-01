# Build against the CUDA development image because FlashAttention may need nvcc.
FROM pytorch/pytorch:2.4.1-cuda12.1-cudnn9-devel

ENV PYTHONUNBUFFERED=1 \
    WAN_DIR=/opt/Wan2.2 \
    WAN21_DIR=/opt/Wan2.1 \
    MODEL_DIR=/models/Wan2.2-TI2V-5B \
    LITE_MODEL_DIR=/models/Wan2.1-T2V-1.3B \
    OUTPUT_DIR=/data/outputs \
    INPUT_DIR=/data/inputs \
    MAX_JOBS=2

WORKDIR /opt
RUN apt-get update && apt-get install -y --no-install-recommends \
    git ffmpeg build-essential ninja-build \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 https://github.com/Wan-Video/Wan2.2.git /opt/Wan2.2 \
    && git clone --depth 1 https://github.com/Wan-Video/Wan2.1.git /opt/Wan2.1

WORKDIR /opt/Wan2.2
RUN grep -v -E "^(torch|torchvision|torchaudio|flash_attn)([<=>].*)?$" requirements.txt > /tmp/wan-requirements.txt \
    && pip install --no-cache-dir -r /tmp/wan-requirements.txt \
    && pip install --no-cache-dir packaging ninja \
    && pip install --no-cache-dir --no-build-isolation flash-attn

WORKDIR /opt/Wan2.1
RUN grep -v -E "^(torch|torchvision|torchaudio|flash_attn)([<=>].*)?$" requirements.txt > /tmp/wan21-requirements.txt \
    && pip install --no-cache-dir -r /tmp/wan21-requirements.txt

WORKDIR /app
COPY app.py /app/app.py
COPY download_model.py /app/download_model.py
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

RUN mkdir -p /models /data/outputs /data/inputs
EXPOSE 7860
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"]
