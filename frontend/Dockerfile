# Frontend image for local use: runs the Vite dev server on port 5173.
FROM node:24-alpine

WORKDIR /app

# Install dependencies first, so this layer is reused when only the code changes.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .

EXPOSE 5173
# --host lets the browser outside the container reach the server.
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
