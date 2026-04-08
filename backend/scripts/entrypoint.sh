#!/bin/bash
set -e

echo "=========================================="
echo "  标书分析系统 - 初始化中..."
echo "=========================================="

# 1. 创建必要目录
mkdir -p /app/logs /app/output /app/documents

# 2. 生成示例招标文档
if [ ! -f /app/documents/sample_bid_document.pdf ]; then
    echo "[初始化] 生成示例招标文档..."
    python /app/scripts/generate_sample_pdf.py /app/documents/sample_bid_document.pdf
fi

# 3. 运行系统检查
echo ""
echo "[系统检查]"
python /app/main.py check

# 4. 自动对示例文档执行 PDF 解析测试（不调用 API，仅验证解析链路）
echo ""
echo "[解析测试] 对示例文档执行 PDF 解析验证..."
python -c "
import sys
sys.path.insert(0, '/app')
from pdf_parsing.parser import PDFParser
from text_analysis.splitter import TextSplitter

parser = PDFParser()
doc = parser.parse('/app/documents/sample_bid_document.pdf')
print(f'  PDF 解析成功: {doc.total_pages} 页, {doc.file_size_mb:.2f} MB')
print(f'  文档标题: {doc.title}')
print(f'  需要 OCR 页数: {len(doc.ocr_needed_pages)}')

splitter = TextSplitter()
chunks = splitter.split(doc.full_text)
print(f'  文本分割完成: {len(chunks)} 个块')
print()
print('  [验证通过] PDF 解析和文本分割链路正常')
"

echo ""
echo "=========================================="
echo "  系统就绪"
echo "  示例文档: /app/documents/sample_bid_document.pdf"
echo "  REST API: http://localhost:8000/docs"
echo ""
echo "  CLI 使用方式:"
echo "    docker exec -it bid-analyzer python main.py check"
echo "    docker exec -it bid-analyzer python main.py analyze /app/documents/sample_bid_document.pdf --no-ocr"
echo "    docker exec -it bid-analyzer python -m pytest tests/ -v"
echo ""
echo "  API 使用方式:"
echo "    curl http://localhost:8000/health"
echo "    curl -X POST http://localhost:8000/api/v1/analyze -F file=@document.pdf"
echo "=========================================="

# 5. 启动 REST API 服务（前台运行，保持容器存活）
exec uvicorn api_server:app --host 0.0.0.0 --port 8000
