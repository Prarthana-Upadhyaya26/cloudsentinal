# Stage 1: install production dependencies.
FROM node:22-alpine AS deps
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev

# Stage 2: minimal runtime. npm/npx are not needed at runtime, and the npm bundled in the
# base image carries its own dependency CVEs, so remove it from the final image.
FROM node:22-alpine
WORKDIR /app
RUN apk add --no-cache --upgrade busybox busybox-binsh ssl_client
RUN rm -rf /usr/local/lib/node_modules/npm /usr/local/bin/npm /usr/local/bin/npx
COPY --from=deps /app/node_modules ./node_modules
COPY package.json ./
COPY src ./src
USER node
EXPOSE 3000
HEALTHCHECK CMD wget -qO- http://localhost:3000/health || exit 1
CMD ["node", "src/server.js"]
