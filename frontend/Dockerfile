FROM node:22-slim AS build
WORKDIR /app
COPY package.json ./
RUN npm install --global pnpm@10.14.0 \
    && pnpm install --no-frozen-lockfile
COPY index.html tsconfig.app.json tsconfig.json tsconfig.node.json vite.config.ts ./
COPY .env.production ./
COPY public/ ./public/
COPY src/ ./src/
RUN pnpm build

FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist/ /usr/share/nginx/html/
EXPOSE 80
