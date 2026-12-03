FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 appuser && mkdir /data && chown appuser:appuser /data
COPY app ./app
USER appuser
EXPOSE 8000
ENV SOCIALGRAPH_DB=/data/socialgraph.db PYTHONUNBUFFERED=1
CMD ["uvicorn","app.main:create_app","--factory","--host","0.0.0.0","--port","8000","--workers","1","--limit-concurrency","40"]
