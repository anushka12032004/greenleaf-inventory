FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV AUTO_SEED=1 SECRET_KEY=change-me
EXPOSE 8000
CMD ["gunicorn", "-b", "0.0.0.0:8000", "run:app"]
