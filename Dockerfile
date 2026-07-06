FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY generate_and_benchmark.py .

ENTRYPOINT ["python", "generate_and_benchmark.py"]
CMD ["--n", "1000000"]
