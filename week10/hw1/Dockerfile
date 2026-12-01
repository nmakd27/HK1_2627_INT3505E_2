# Stage 1: Build venv & dependencies
FROM python:3.12-slim AS build
WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Stage 2: Runtime
FROM python:3.12-slim
ENV PATH="/opt/venv/bin:$PATH"
COPY --from=build /opt/venv /opt/venv
WORKDIR /app
COPY . .

# Chạy bằng user non-root bảo mật (UID 65532)
USER 65532:65532
EXPOSE 8000
CMD ["/opt/venv/bin/gunicorn", "-b", "0.0.0.0:8000", "app:app"]