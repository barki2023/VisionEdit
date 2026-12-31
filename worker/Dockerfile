FROM pytorch/pytorch:2.4.1-cuda12.1-cudnn9-runtime

ENV PYTHONUNBUFFERED=1
ENV WAN_DIR=/opt/Wan2.2
ENV MODEL_DIR=/models/Wan2.2-TI2V-5B
ENV OUTPUT_DIR=/data/outputs
ENV INPUT_DIR=/data/inputs

WORKDIR /opt
RUN apt-get update && apt-get install -y --no-install-recommends git ffmpeg && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 https://github.com/Wan-Video/Wan2.2.git /opt/Wan2.2
WORKDIR /opt/Wan2.2
RUN pip install --no-cache-dir -r requirements.txt

WORKDIR /app
COPY app.py /app/app.py
COPY download_model.py /app/download_model.py
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

RUN mkdir -p /models /data/outputs /data/inputs
EXPOSE 7860
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"]
