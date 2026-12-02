FROM public.ecr.aws/docker/library/python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir boto3==1.44.17
COPY summarize.py worker.py ./
USER 1000
CMD ["python", "-u", "worker.py"]
