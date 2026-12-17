FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /opt/onco

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates dcm2niix libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY segmentation/requirements-imaging.txt requirements-container.txt ./
RUN python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.10.0+cpu \
    && python -m pip install --no-cache-dir -r requirements-imaging.txt -r requirements-container.txt

RUN groupadd --system onco && useradd --system --gid onco --create-home onco \
    && install -d -o onco -g onco /var/lib/onco
COPY . .
USER onco
EXPOSE 8080
CMD ["python", "research_server.py", "--no-browser", "--host", "0.0.0.0", "--port", "8080"]
