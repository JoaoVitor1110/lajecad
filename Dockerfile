# 1) Compila o frontend React
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# 2) Conversor de DWG para DXF (tools/dwg2dxf, sobre o acadrust: Rust puro, MPL-2.0). Esta etapa só depende de
#    tools/dwg2dxf: depois da primeira vez o Docker reaproveita o cache e o deploy não compila de novo.
#    Um processo por vez e sem otimização: ~45 s e ~1,3 GB de memória no pico
FROM rust:1.97-slim-trixie AS dwg
WORKDIR /src
COPY tools/dwg2dxf ./
RUN cargo build --release --locked -j 1 && install -m 755 target/release/lajecad-dwg2dxf /usr/local/bin/

# 3) Backend FastAPI servindo a API e as telas
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY --from=web /web/dist ./static
COPY --from=dwg /usr/local/bin/lajecad-dwg2dxf /usr/local/bin/lajecad-dwg2dxf
RUN useradd --create-home appuser && mkdir -p /app/backups && chown appuser /app/backups
USER appuser
# cópias diárias do banco: monte um volume do Easypanel em /app/backups para elas sobreviverem ao deploy
ENV BACKUP_DIR=/app/backups
# porta interna do contêiner; mude com a variável PORT se precisar (o domínio no Easypanel aponta para ela)
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --proxy-headers --forwarded-allow-ips='*'"]
