FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY satpass satpass
RUN pip install --no-cache-dir . && useradd --system app && mkdir /cache && chown app /cache
USER app
ENV SATPASS_CACHE=/cache
EXPOSE 8000
CMD ["sh", "-c", "uvicorn --factory satpass.api:create_app --host 0.0.0.0 --port ${PORT:-8000}"]
