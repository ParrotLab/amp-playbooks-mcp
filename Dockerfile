FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
# Copy every root-level config file (config.json by default, plus any extra like
# amp-example-config.json selected via the CONFIG_FILE env var).
COPY *.json ./
COPY playbooks ./playbooks
COPY assets ./assets
ENV PYTHONPATH=/app/src
ENV PORT=8000
EXPOSE 8000
CMD ["python", "-m", "amp_playbooks_mcp.server"]
