FROM public.ecr.aws/docker/library/python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir boto3==1.44.17
# slimmer image: copy only the entry point
COPY worker.py ./
ARG VERSION=dev
ENV WORKER_VERSION=$VERSION
USER 1000
CMD ["python", "-u", "worker.py"]
