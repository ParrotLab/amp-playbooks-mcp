FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY playbooks.json ./
COPY playbooks ./playbooks
COPY assets ./assets
ENV PYTHONPATH=/app/src
ENV PORT=8000
EXPOSE 8000
CMD ["python", "-m", "amp_playbooks_mcp.server"]
