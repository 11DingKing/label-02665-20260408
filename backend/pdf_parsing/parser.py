"""PDF 解析器 - 基于 PyMuPDF 实现高性能 PDF 文本提取"""
from dataclasses import dataclass, field
from pathlib import Path

import fitz

from configs.settings import get_settings
from utils.exceptions import PDFParseError, InvalidFileError
from utils.file_utils import is_pdf_file, get_file_size_mb
from utils.logger import get_logger
from utils.text_utils import clean_text

logger = get_logger("pdf_parsing")


@dataclass
class PageResult:
    """单页解析结果"""
    page_number: int
    text: str
    has_images: bool
    needs_ocr: bool
    image_count: int = 0
    text_length: int = 0

    def __post_init__(self):
        self.text_length = len(self.text)


@dataclass
class PDFDocument:
    """PDF 文档解析结果"""
    file_path: str
    total_pages: int
    file_size_mb: float
    title: str = ""
    author: str = ""
    pages: list[PageResult] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        """拼接所有页面文本"""
        return "\n\n".join(p.text for p in self.pages if p.text)

    @property
    def ocr_needed_pages(self) -> list[int]:
        """需要 OCR 的页码列表"""
        return [p.page_number for p in self.pages if p.needs_ocr]


class PDFParser:
    """PDF 文档解析器

    基于 PyMuPDF 实现，支持：
    - 文本提取与清洗
    - 图片检测与 OCR 需求判断
    - 元数据读取
    - 页面渲染为图片（供 OCR 使用）
    """

    def __init__(self):
        self.settings = get_settings()
        self.min_text_threshold = 50

    def parse(self, file_path: str) -> PDFDocument:
        """解析 PDF 文件

        Args:
            file_path: PDF 文件路径

        Returns:
            PDFDocument 解析结果

        Raises:
            InvalidFileError: 文件不存在或非 PDF
            PDFParseError: PDF 解析失败
        """
        path = Path(file_path)
        if not path.exists():
            raise InvalidFileError(f"文件不存在: {file_path}")
        if not is_pdf_file(path):
            raise InvalidFileError(f"非有效 PDF 文件: {file_path}")

        file_size = get_file_size_mb(path)
        logger.info(f"开始解析 PDF: {path.name} ({file_size:.1f} MB)")

        try:
            doc = fitz.open(str(path))
        except Exception as e:
            raise PDFParseError(f"无法打开 PDF 文件: {e}", detail=str(e))

        total_pages = min(len(doc), self.settings.pdf_max_pages)
        if len(doc) > self.settings.pdf_max_pages:
            logger.warning(
                f"PDF 页数 ({len(doc)}) 超过上限，仅处理前 {total_pages} 页"
            )

        metadata = doc.metadata or {}
        pdf_doc = PDFDocument(
            file_path=str(path),
            total_pages=total_pages,
            file_size_mb=file_size,
            title=metadata.get("title", ""),
            author=metadata.get("author", ""),
        )

        for page_num in range(total_pages):
            page_result = self._parse_page(doc[page_num], page_num + 1)
            pdf_doc.pages.append(page_result)
            if (page_num + 1) % 50 == 0:
                logger.info(f"已解析 {page_num + 1}/{total_pages} 页")

        doc.close()

        ocr_count = len(pdf_doc.ocr_needed_pages)
        logger.info(
            f"PDF 解析完成: {total_pages} 页, "
            f"{ocr_count} 页需要 OCR"
        )
        return pdf_doc

    def _parse_page(self, page, page_number: int) -> PageResult:
        """解析单页内容

        Args:
            page: PyMuPDF 页面对象
            page_number: 页码（从 1 开始）

        Returns:
            PageResult 页面解析结果
        """
        try:
            raw_text = page.get_text("text")
            text = clean_text(raw_text)
            image_list = page.get_images(full=True)
            image_count = len(image_list)
            has_images = image_count > 0
            needs_ocr = len(text) < self.min_text_threshold and has_images

            return PageResult(
                page_number=page_number,
                text=text,
                has_images=has_images,
                needs_ocr=needs_ocr,
                image_count=image_count,
            )
        except Exception as e:
            logger.warning(f"第 {page_number} 页解析异常: {e}")
            return PageResult(
                page_number=page_number,
                text="",
                has_images=False,
                needs_ocr=True,
            )

    def extract_text(self, page) -> str:
        """提取单页文本（设计文档接口）

        Args:
            page: PyMuPDF 页面对象

        Returns:
            清洗后的文本内容
        """
        try:
            raw_text = page.get_text("text")
            return clean_text(raw_text)
        except Exception as e:
            logger.warning(f"文本提取失败: {e}")
            return ""

    def detect_ocr_need(self, page) -> bool:
        """检测页面是否需要 OCR（设计文档接口）

        判断逻辑：文本长度低于阈值且页面包含图片时，认为需要 OCR。

        Args:
            page: PyMuPDF 页面对象

        Returns:
            是否需要 OCR
        """
        text = self.extract_text(page)
        image_list = page.get_images(full=True)
        return len(text) < self.min_text_threshold and len(image_list) > 0

    def get_metadata(self, file_path: str) -> dict:
        """获取 PDF 元数据（设计文档接口）

        Args:
            file_path: PDF 文件路径

        Returns:
            元数据字典，包含 title、author、subject、keywords 等
        """
        path = Path(file_path)
        if not path.exists():
            raise InvalidFileError(f"文件不存在: {file_path}")
        try:
            doc = fitz.open(str(path))
            metadata = doc.metadata or {}
            doc.close()
            return metadata
        except Exception as e:
            raise PDFParseError(f"读取元数据失败: {e}")

    def extract_page_image(
        self, file_path: str, page_number: int, dpi: int = 0
    ) -> bytes:
        """将指定页面渲染为 PNG 图片

        Args:
            file_path: PDF 文件路径
            page_number: 页码（从 1 开始）
            dpi: 渲染 DPI（默认使用配置值）

        Returns:
            PNG 图片字节数据

        Raises:
            PDFParseError: 渲染失败
        """
        if dpi <= 0:
            dpi = self.settings.pdf_dpi
        try:
            doc = fitz.open(file_path)
            page = doc[page_number - 1]
            zoom = dpi / 72.0
            matrix = fitz.Matrix(zoom, zoom)
            pixmap = page.get_pixmap(matrix=matrix)
            img_bytes = pixmap.tobytes("png")
            doc.close()
            return img_bytes
        except Exception as e:
            raise PDFParseError(
                f"页面渲染失败 (第 {page_number} 页): {e}"
            )
