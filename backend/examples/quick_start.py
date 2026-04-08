"""快速入门示例 - 展示系统基本使用流程

Usage:
    cd backend
    python -m examples.quick_start <pdf_path>
"""
import sys
from pathlib import Path

# 确保项目根目录在 path 中
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from configs.settings import get_settings
from utils.logger import setup_logger, get_logger
from pdf_parsing import PDFParser
from text_analysis import TextSplitter

logger = get_logger("example")


def demo_pdf_parse(pdf_path: str) -> None:
    """演示 PDF 解析流程"""
    print("=" * 60)
    print("标书分析系统 - 快速入门示例")
    print("=" * 60)

    # 1. 初始化配置
    settings = get_settings()
    setup_logger(settings.log_dir, settings.log_level)
    print(f"\n[1] 配置加载完成: {settings.app_name} v{settings.app_version}")

    # 2. 解析 PDF
    print(f"\n[2] 开始解析 PDF: {pdf_path}")
    parser = PDFParser()
    pdf_doc = parser.parse(pdf_path)
    print(f"    总页数: {pdf_doc.total_pages}")
    print(f"    文件大小: {pdf_doc.file_size_mb:.1f} MB")
    print(f"    需要 OCR: {len(pdf_doc.ocr_needed_pages)} 页")

    # 3. 文本分割
    print(f"\n[3] 文本分割")
    splitter = TextSplitter()
    full_text = pdf_doc.full_text
    chunks = splitter.split(full_text)
    print(f"    总文本长度: {len(full_text)} 字符")
    print(f"    分割为 {len(chunks)} 个块")

    if chunks:
        print(f"\n[4] 第一个文本块预览:")
        preview = chunks[0].content[:200]
        print(f"    {preview}...")

    print(f"\n{'=' * 60}")
    print("示例完成。如需完整分析，请使用: python main.py analyze <pdf_path>")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python -m examples.quick_start <pdf_path>")
        sys.exit(1)
    demo_pdf_parse(sys.argv[1])
