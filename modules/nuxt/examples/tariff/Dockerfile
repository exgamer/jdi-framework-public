# Build stage: dependencies from the lock, then the Nitro bundle
FROM node:24.22.3-slim AS build
WORKDIR /app
RUN npm install -g pnpm@12.19.0
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile --ignore-scripts
COPY . .
RUN pnpm build

# Runtime stage: only the self-contained .output, no sources and no node_modules
FROM node:24.22.3-slim
WORKDIR /app
ENV NODE_ENV=production HOST=0.0.0.0 PORT=3000
COPY --from=build --chown=node:node /app/.output ./.output
USER node
EXPOSE 3000
CMD ["node", ".output/server/index.mjs"]
