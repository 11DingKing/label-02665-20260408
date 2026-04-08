"""OCR 处理模块测试 - 使用 mock 避免依赖 PaddleOCR"""
import io
import pytest
from unittest.mock import MagicMock, patch, PropertyMock

import numpy as np
from PIL import Image

from ocr_processing.processor import OCRProcessor
from utils.exceptions import OCRError


@pytest.fixture
def mock_ocr_processor():
    """创建带 mock 引擎的 OCR 处理器"""
    processor = OCRProcessor.__new__(OCRProcessor)
    processor.settings = MagicMock()
    processor.settings.ocr_lang = "ch"
    processor.settings.ocr_use_gpu = False
    processor.settings.ocr_confidence_threshold = 0.6
    processor._ocr_engine = MagicMock()
    return processor


class TestOCRProcessor:
    def test_recognize_valid_image(self, mock_ocr_processor, sample_image_bytes):
        """测试正常图片识别"""
        mock_ocr_processor._ocr_engine.ocr.return_value = [
            [
                [[[0, 0], [100, 0], [100, 20], [0, 20]], ("招标文件", 0.95)],
                [[[0, 30], [100, 30], [100, 50], [0, 50]], ("技术要求", 0.88)],
            ]
        ]
        result = mock_ocr_processor.recognize(sample_image_bytes)
        assert "招标文件" in result
        assert "技术要求" in result

    def test_recognize_empty_result(self, mock_ocr_processor, sample_image_bytes):
        """OCR 无结果时返回空字符串"""
        mock_ocr_processor._ocr_engine.ocr.return_value = [None]
        result = mock_ocr_processor.recognize(sample_image_bytes)
        assert result == ""

    def test_recognize_filters_low_confidence(self, mock_ocr_processor, sample_image_bytes):
        """低置信度结果应被过滤"""
        mock_ocr_processor._ocr_engine.ocr.return_value = [
            [
                [[[0, 0], [100, 0], [100, 20], [0, 20]], ("高置信度", 0.95)],
                [[[0, 30], [100, 30], [100, 50], [0, 50]], ("低置信度", 0.3)],
            ]
        ]
        result = mock_ocr_processor.recognize(sample_image_bytes)
        assert "高置信度" in result
        assert "低置信度" not in result

    def test_recognize_invalid_image_data(self, mock_ocr_processor):
        """无效图片数据应抛出 OCRError"""
        with pytest.raises(OCRError, match="图片数据无效"):
            mock_ocr_processor.recognize(b"not an image")

    def test_batch_recognize(self, mock_ocr_processor, sample_image_bytes):
        """批量识别测试"""
        mock_ocr_processor._ocr_engine.ocr.return_value = [
            [[[[0, 0], [100, 0], [100, 20], [0, 20]], ("文本", 0.9)]]
        ]
        results = mock_ocr_processor.batch_recognize([sample_image_bytes, sample_image_bytes])
        assert len(results) == 2
        assert all("文本" in r for r in results)

    def test_batch_recognize_partial_failure(self, mock_ocr_processor, sample_image_bytes):
        """批量识别中部分失败应返回空字符串"""
        results = mock_ocr_processor.batch_recognize([b"bad", sample_image_bytes])
        assert len(results) == 2
        assert results[0] == ""  # 失败的返回空

    def test_post_process_empty(self, mock_ocr_processor):
        assert mock_ocr_processor.post_process("") == ""

    def test_post_process_cleans_text(self, mock_ocr_processor):
        result = mock_ocr_processor.post_process("  hello   world  ")
        assert result == "hello world"

    def test_extract_text_string_format(self, mock_ocr_processor):
        """处理 OCR 结果中 text_info 为纯字符串的情况"""
        ocr_result = [
            [[[0, 0], [100, 0], [100, 20], [0, 20]], "纯字符串结果"],
        ]
        result = mock_ocr_processor._extract_text(ocr_result)
        assert "纯字符串结果" in result

    def test_extract_text_short_line_info(self, mock_ocr_processor):
        """line_info 长度不足时应跳过"""
        ocr_result = [
            [[[0, 0], [100, 0]]],  # 只有坐标，没有文本
        ]
        result = mock_ocr_processor._extract_text(ocr_result)
        assert result == ""
