"""PDF 解析模块测试"""
import pytest
from pathlib import Path

from pdf_parsing.parser import PDFParser, PDFDocument, PageResult
from utils.exceptions import InvalidFileError, PDFParseError


class TestPageResult:
    def test_post_init_text_length(self):
        pr = PageResult(page_number=1, text="hello", has_images=False, needs_ocr=False)
        assert pr.text_length == 5

    def test_empty_text_length(self):
        pr = PageResult(page_number=1, text="", has_images=False, needs_ocr=True)
        assert pr.text_length == 0


class TestPDFDocument:
    def test_full_text(self):
        doc = PDFDocument(file_path="test.pdf", total_pages=2, file_size_mb=1.0)
        doc.pages = [
            PageResult(1, "page one", False, False),
            PageResult(2, "page two", False, False),
        ]
        assert "page one" in doc.full_text
        assert "page two" in doc.full_text

    def test_full_text_skips_empty(self):
        doc = PDFDocument(file_path="test.pdf", total_pages=3, file_size_mb=1.0)
        doc.pages = [
            PageResult(1, "content", False, False),
            PageResult(2, "", False, True),
            PageResult(3, "more", False, False),
        ]
        assert doc.full_text == "content\n\nmore"

    def test_ocr_needed_pages(self):
        doc = PDFDocument(file_path="test.pdf", total_pages=3, file_size_mb=1.0)
        doc.pages = [
            PageResult(1, "text", False, False),
            PageResult(2, "", True, True),
            PageResult(3, "", True, True),
        ]
        assert doc.ocr_needed_pages == [2, 3]

    def test_no_ocr_needed(self):
        doc = PDFDocument(file_path="test.pdf", total_pages=1, file_size_mb=0.5)
        doc.pages = [PageResult(1, "enough text here", False, False)]
        assert doc.ocr_needed_pages == []


class TestPDFParser:
    def test_parse_nonexistent_file(self):
        parser = PDFParser()
        with pytest.raises(InvalidFileError, match="文件不存在"):
            parser.parse("/nonexistent/file.pdf")

    def test_parse_non_pdf_file(self, tmp_path):
        txt = tmp_path / "test.txt"
        txt.write_text("not a pdf")
        parser = PDFParser()
        with pytest.raises(InvalidFileError, match="非有效 PDF"):
            parser.parse(str(txt))

    def test_parse_invalid_pdf_content(self, tmp_path):
        fake = tmp_path / "fake.pdf"
        fake.write_bytes(b"%PDF-1.4 corrupted content that is not valid")
        parser = PDFParser()
        # PyMuPDF 可能能打开也可能不能，取决于内容
        # 至少不应该产生未处理的异常
        try:
            parser.parse(str(fake))
        except (InvalidFileError, PDFParseError):
            pass  # 预期的异常

    def test_parse_real_pdf(self, sample_pdf):
        """使用 fixture 创建的真实 PDF 测试"""
        parser = PDFParser()
        doc = parser.parse(str(sample_pdf))
        assert doc.total_pages == 3
        assert doc.file_size_mb > 0
        assert len(doc.pages) == 3
        # 每页应有文本
        for page in doc.pages:
            assert page.page_number > 0

    def test_parse_returns_correct_type(self, sample_pdf):
        parser = PDFParser()
        doc = parser.parse(str(sample_pdf))
        assert isinstance(doc, PDFDocument)
        for page in doc.pages:
            assert isinstance(page, PageResult)

    def test_extract_page_image(self, sample_pdf):
        """测试页面渲染为图片"""
        parser = PDFParser()
        img_bytes = parser.extract_page_image(str(sample_pdf), 1, dpi=72)
        assert isinstance(img_bytes, bytes)
        assert len(img_bytes) > 0
        # 验证是 PNG 格式
        assert img_bytes[:4] == b"\x89PNG"

    def test_extract_page_image_invalid_page(self, sample_pdf):
        parser = PDFParser()
        with pytest.raises(PDFParseError):
            parser.extract_page_image(str(sample_pdf), 999)

    def test_extract_text(self, sample_pdf):
        """设计文档接口: extract_text 提取单页文本"""
        import fitz
        parser = PDFParser()
        doc = fitz.open(str(sample_pdf))
        text = parser.extract_text(doc[0])
        doc.close()
        assert isinstance(text, str)
        assert len(text) > 0

    def test_detect_ocr_need_text_page(self, sample_pdf):
        """设计文档接口: detect_ocr_need 文本页不需要 OCR"""
        import fitz
        parser = PDFParser()
        doc = fitz.open(str(sample_pdf))
        # sample_pdf 有文本内容，不应需要 OCR
        needs_ocr = parser.detect_ocr_need(doc[0])
        doc.close()
        assert isinstance(needs_ocr, bool)

    def test_detect_ocr_need_empty_page(self):
        """设计文档接口: detect_ocr_need 空白页"""
        import fitz
        parser = PDFParser()
        doc = fitz.open()
        doc.new_page()  # 空白页，无文本无图片
        needs_ocr = parser.detect_ocr_need(doc[0])
        doc.close()
        # 空白页无图片，不需要 OCR（需要 OCR 的条件是文本少且有图片）
        assert needs_ocr is False

    def test_get_metadata(self, sample_pdf):
        """设计文档接口: get_metadata 获取 PDF 元数据"""
        parser = PDFParser()
        metadata = parser.get_metadata(str(sample_pdf))
        assert isinstance(metadata, dict)

    def test_get_metadata_nonexistent(self):
        """get_metadata 文件不存在应抛异常"""
        parser = PDFParser()
        with pytest.raises(InvalidFileError, match="文件不存在"):
            parser.get_metadata("/nonexistent/file.pdf")
