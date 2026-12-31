FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY iot ./iot
COPY main.py .
ENV IOT_CONFIG=/data/config.json
ENV IOT_BUFFER=/data/buffer.json
ENV IOT_SERVER_URL=http://api:8000
VOLUME /data
CMD ["python", "main.py", "run"]