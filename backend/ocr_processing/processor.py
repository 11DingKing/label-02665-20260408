"""OCR 处理器 - 基于 PaddleOCR 实现中文文字识别"""
import io
from typing import Optional

import numpy as np
from PIL import Image

from configs.settings import get_settings
from utils.exceptions import OCRError
from utils.logger import get_logger
from utils.text_utils import clean_text

logger = get_logger("ocr_processing")


class OCRProcessor:
    """OCR 文字识别处理器

    使用 PaddleOCR 进行中文文字识别，支持：
    - 单张图片识别
    - 批量图片识别
    - 识别结果后处理与置信度过滤
    """

    def __init__(self):
        self.settings = get_settings()
        self._ocr_engine = None

    @property
    def ocr_engine(self):
        """延迟加载 OCR 引擎（首次使用时初始化）"""
        if self._ocr_engine is None:
            self._ocr_engine = self._init_engine()
        return self._ocr_engine

    def _init_engine(self):
        """初始化 PaddleOCR 引擎"""
        try:
            from paddleocr import PaddleOCR
            engine = PaddleOCR(
                use_angle_cls=True,
                lang=self.settings.ocr_lang,
                use_gpu=self.settings.ocr_use_gpu,
                show_log=False,
            )
            logger.info("PaddleOCR 引擎初始化成功")
            return engine
        except ImportError:
            raise OCRError(
                "PaddleOCR 未安装",
                detail="请执行: pip install paddlepaddle paddleocr",
            )
        except Exception as e:
            raise OCRError(f"OCR 引擎初始化失败: {e}")

    def recognize(self, image_data: bytes) -> str:
        """对单张图片进行 OCR 识别

        Args:
            image_data: PNG/JPG 图片字节数据

        Returns:
            识别出的文本
        """
        try:
            image = Image.open(io.BytesIO(image_data))
            img_array = np.array(image)
        except Exception as e:
            raise OCRError(f"图片数据无效: {e}")

        try:
            results = self.ocr_engine.ocr(img_array, cls=True)
        except Exception as e:
            raise OCRError(f"OCR 识别失败: {e}")

        if not results or not results[0]:
            logger.warning("OCR 未识别到任何文本")
            return ""

        return self._extract_text(results[0])

    def batch_recognize(self, images: list[bytes]) -> list[str]:
        """批量 OCR 识别

        Args:
            images: 图片字节数据列表

        Returns:
            识别文本列表
        """
        results = []
        total = len(images)
        for idx, img_data in enumerate(images, 1):
            try:
                text = self.recognize(img_data)
                results.append(text)
            except OCRError as e:
                logger.warning(f"第 {idx}/{total} 张图片识别失败: {e.message}")
                results.append("")
            if idx % 10 == 0:
                logger.info(f"OCR 进度: {idx}/{total}")
        logger.info(f"批量 OCR 完成: {total} 张图片")
        return results

    def _extract_text(self, ocr_result: list) -> str:
        """从 OCR 结果中提取文本并过滤低置信度结果"""
        lines = []
        threshold = self.settings.ocr_confidence_threshold
        for line_info in ocr_result:
            if len(line_info) < 2:
                continue
            text_info = line_info[1]
            if isinstance(text_info, tuple) and len(text_info) == 2:
                text, confidence = text_info
                if confidence >= threshold:
                    lines.append(text)
            elif isinstance(text_info, str):
                lines.append(text_info)
        raw_text = "\n".join(lines)
        return self.post_process(raw_text)

    def post_process(self, text: str) -> str:
        """OCR 结果后处理：清洗文本"""
        if not text:
            return ""
        return clean_text(text)
