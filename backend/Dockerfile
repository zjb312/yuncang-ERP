ARG REGISTRY=docker.m.daocloud.io/library
FROM ${REGISTRY}/python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -i https://mirrors.aliyun.com/pypi/simple/ -r requirements.txt
COPY main.py excel_io.py .
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000"]
