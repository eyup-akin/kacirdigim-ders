FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ backend/
COPY frontend/ frontend/
COPY scripts/nvidia_indeksle.py scripts/
# data/ volume olarak bağlanır; ilk kurulumda imajdaki demo verisi kopyalanır
COPY data/ /app/data-ilk/
COPY docker-baslat.sh .
EXPOSE 8000
CMD ["./docker-baslat.sh"]
