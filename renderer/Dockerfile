FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium ca-certificates fonts-dejavu-core fonts-liberation \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --fetch-retries=1 --fetch-timeout=30000 && npm cache clean --force
COPY renderer.js ./
ENV CHROME_PATH=/usr/bin/chromium
USER node
EXPOSE 9100 5052
CMD ["node", "renderer.js", "--port", "9100"]
