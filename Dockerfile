FROM python:3.12-slim
WORKDIR /app
COPY . /app
RUN pip install --no-cache-dir numpy pillow || true
ENV PORT=8765
EXPOSE 8765
CMD ["python3", "app.py"]
