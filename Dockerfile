FROM python:3.12-slim
WORKDIR /app
COPY coincheck/requirements.txt ./req.txt
RUN pip install --no-cache-dir -r req.txt
COPY narrativ ./narrativ
COPY coincheck ./coincheck
ENV PORT=8000
CMD ["sh", "-c", "uvicorn coincheck.app:app --host 0.0.0.0 --port ${PORT}"]
