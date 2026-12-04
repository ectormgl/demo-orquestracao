FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir pymysql==1.1.1 cryptography
COPY app.py .
EXPOSE 8000
CMD ["python", "-u", "app.py"]
