"""pytest 配置与共享 fixtures"""
import json
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# 确保项目根目录在 sys.path 中
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# 测试前清除 get_settings 缓存，避免跨测试污染
from configs.settings import get_settings
get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    """每个测试前清除配置缓存"""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def tmp_output_dir(tmp_path):
    """临时输出目录"""
    out = tmp_path / "output"
    out.mkdir()
    return out


@pytest.fixture
def sample_pdf(tmp_path):
    """创建一个最小可用的真实 PDF 文件用于测试"""
    import fitz
    pdf_path = tmp_path / "sample.pdf"
    doc = fitz.open()
    # 添加3页，每页有中文文本
    texts = [
        "第一章 项目概述\n本项目为标书分析系统开发项目。",
        "第二章 技术要求\n投标人须具备相关资质证书。评分标准如下。",
        "第三章 商务条款\n投标截止时间为2025年12月31日。",
    ]
    for text in texts:
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 72), text, fontname="china-s", fontsize=12)
    doc.save(str(pdf_path))
    doc.close()
    return pdf_path


@pytest.fixture
def sample_image_bytes():
    """创建一个简单的测试图片字节数据"""
    from PIL import Image
    import io
    img = Image.new("RGB", (200, 100), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def mock_deepseek_client():
    """模拟 DeepSeek API 客户端"""
    client = MagicMock()
    client.chat.return_value = json.dumps({
        "requirements": ["资质要求A", "技术要求B"],
        "technical_specs": ["规格1"],
        "qualifications": ["资质1"],
    })
    client.health_check.return_value = True
    return client


@pytest.fixture
def sample_text_chunks():
    """创建测试用文本块"""
    from text_analysis.splitter import TextChunk
    return [
        TextChunk(index=0, content="第一章 项目概述，本项目为标书分析系统。", token_count=20),
        TextChunk(index=1, content="第二章 技术要求，投标人须具备资质。", token_count=18),
        TextChunk(index=2, content="第三章 评分标准，技术分占60%。", token_count=15),
    ]
