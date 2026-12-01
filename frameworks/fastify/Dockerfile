# `docker build --target lockfile --output <dir>` updates package-lock.json
# from package.json (npm is not needed locally); the image itself installs
# from the committed lockfile.
FROM node:26.13.1-trixie-slim@sha256:abe7e5a82b61a8ef67b315b85497c9e65173387ccf2f4a029248184b8e020be5 AS resolve
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm install --package-lock-only --no-audit --no-fund

FROM scratch AS lockfile
COPY --from=resolve /app/package-lock.json /

# Node.js 26 (the active LTS release), production dependencies from the lockfile.
FROM node:26.13.1-trixie-slim@sha256:abe7e5a82b61a8ef67b315b85497c9e65173387ccf2f4a029248184b8e020be5
ENV NODE_ENV=production
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund && npm cache clean --force
COPY app.js browser.js server.js ./
COPY views ./views
# Record the resolved versions of the main packages for the results.
RUN mkdir /bench && node -e "const fs = require('node:fs'); \
console.log('node', process.versions.node); \
for (const n of ['fastify', '@fastify/postgres', 'pg', '@fastify/view', 'ejs', '@fastify/formbody', '@fastify/cookie', '@fastify/csrf-protection', '@fastify/secure-session', 'bcryptjs']) \
  console.log(n, JSON.parse(fs.readFileSync('node_modules/' + n + '/package.json', 'utf8')).version)" \
    > /bench/versions.txt && cat /bench/versions.txt
USER node
EXPOSE 8080
# node directly (not npm start), so the server process receives the signals.
CMD ["node", "server.js"]
