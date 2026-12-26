FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
RUN groupadd -g 1000 demo && useradd -m -u 1000 -g demo demo
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER demo
EXPOSE 7860
CMD ["sh","-c","exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-7860} --workers 1 --no-access-log"]
