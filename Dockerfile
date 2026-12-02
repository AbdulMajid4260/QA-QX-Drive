FROM node:22-bookworm-slim AS frontend
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir --require-hashes -r requirements.txt
RUN python -m pip install --no-cache-dir "uvicorn[standard]>=0.30"
RUN groupadd --gid 10001 Qx && useradd --uid 10001 --gid Qx --create-home Qx
COPY --chown=Qx:Qx manage.py ./
COPY --chown=Qx:Qx config ./config
COPY --chown=Qx:Qx drive ./drive
COPY --chown=Qx:Qx scripts/serve.py ./serve.py
RUN mkdir -p .local collected-static && chown Qx:Qx .local collected-static
COPY --from=frontend --chown=Qx:Qx /ui/dist/ ./drive/static/portal/
USER Qx
EXPOSE 8000
CMD ["python","serve.py"]
