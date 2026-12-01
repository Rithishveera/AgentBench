FROM node:22-alpine AS base
RUN corepack enable
WORKDIR /workspace

FROM base AS deps
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY frontend/package.json frontend/package.json
RUN pnpm install --frozen-lockfile

FROM deps AS builder
COPY . .
ENV AGENTBENCH_API_URL=http://api:8000
ENV API_KEY=build-only-placeholder
ENV AGENTBENCH_STANDALONE=1
RUN pnpm --filter @agentbench/web build

FROM node:22-alpine AS runner
ENV NODE_ENV=production
ENV HOSTNAME=0.0.0.0
ENV PORT=3000
WORKDIR /workspace
COPY --from=builder /workspace/frontend/.next/standalone ./
COPY --from=builder /workspace/frontend/.next/static ./frontend/.next/static
COPY --from=builder /workspace/frontend/public ./frontend/public
EXPOSE 3000
CMD ["node", "frontend/server.js"]