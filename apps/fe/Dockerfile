FROM node:26-slim AS builder

WORKDIR /repo
RUN npm install -g pnpm@12.23.0

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml nx.json ./
COPY apps/fe/package.json ./apps/fe/
RUN pnpm install --frozen-lockfile --filter @survey-collector/fe...

COPY apps/fe ./apps/fe
COPY apps/be/agent_requests.json ./apps/be/
RUN pnpm --filter @survey-collector/fe build

FROM nginx:1.27-alpine

COPY --from=builder /repo/apps/fe/dist /usr/share/nginx/html
COPY deploy/nginx/docker-frontend.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
