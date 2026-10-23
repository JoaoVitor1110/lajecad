# 1) Compila o frontend React
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# 2) Conversor de DWG (dwg2dxf do LibreDWG, GPLv3), compilado num binário só. Esta etapa não depende do código
#    do projeto: depois da primeira vez o Docker reaproveita o cache e o deploy não compila de novo.
#    Só a leitura e só o dwg2dxf, sem otimização e um arquivo por vez: ~2 min e ~1 GB de memória no pico
#    (com as opções padrão eram 9 min e até 3 GB, o que pode derrubar outro app na mesma VPS)
FROM python:3.12-slim AS dwg
ARG LIBREDWG=0.13.3
ARG LIBREDWG_SHA256=83f1f6e78a744777a481ff4520e4cef3f8ac4b2c1c25671077ca12fe81e8816e
RUN apt-get update && apt-get install -y --no-install-recommends build-essential ca-certificates curl xz-utils \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /src
RUN curl -fsSL -o libredwg.tar.xz "https://github.com/LibreDWG/libredwg/releases/download/${LIBREDWG}/libredwg-${LIBREDWG}.tar.xz" \
 && echo "${LIBREDWG_SHA256}  libredwg.tar.xz" | sha256sum -c - \
 && tar xf libredwg.tar.xz && cd "libredwg-${LIBREDWG}" \
 && ./configure --disable-shared --enable-static --disable-bindings --disable-write --disable-dependency-tracking \
      CFLAGS="-O0 -g0" \
 && make -j1 -C src && make -j1 -C programs dwg2dxf \
 && install -s -m 755 programs/dwg2dxf /usr/local/bin/dwg2dxf

# 3) Backend FastAPI servindo a API e as telas
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY --from=web /web/dist ./static
COPY --from=dwg /usr/local/bin/dwg2dxf /usr/local/bin/dwg2dxf
RUN useradd --create-home appuser
USER appuser
# porta interna do contêiner; mude com a variável PORT se precisar (o domínio no Easypanel aponta para ela)
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --proxy-headers --forwarded-allow-ips='*'"]
