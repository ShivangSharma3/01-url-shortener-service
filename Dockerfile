FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY url_shortener/ ./url_shortener/
COPY frontend/ ./frontend/
COPY core/ ./core/
RUN useradd --create-home appuser
USER appuser
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "core.main:app", "--host", "0.0.0.0"]
