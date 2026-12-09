# INTENTIONALLY VULNERABLE (experiment 4): old, end-of-life base image, runs as root.
FROM node:14-buster
WORKDIR /app
# package.json only (no lockfile): old npm 6 can't read lockfile v3, and lodash is pinned in package.json.
COPY package.json ./
RUN npm install --omit=dev
COPY src ./src
EXPOSE 3000
CMD ["node", "src/server.js"]
