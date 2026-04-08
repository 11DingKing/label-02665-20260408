FROM python:3.11-slim

WORKDIR /app

# 安装系统依赖（PDF 处理和 OCR 需要的库）
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# 先复制 requirements 利用 Docker 缓存
COPY requirements.txt .
RUN pip install uv && \
    uv pip install --system --no-cache -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/

# 复制项目代码
COPY . .

# 创建必要目录
RUN mkdir -p logs output documents

# 设置 entrypoint 可执行权限
RUN chmod +x /app/scripts/entrypoint.sh

# 如果没有 .env 文件，从 .env.example 创建默认配置
RUN if [ ! -f /app/.env ]; then cp /app/.env.example /app/.env 2>/dev/null || true; fi

EXPOSE 8000

CMD ["/app/scripts/entrypoint.sh"]
