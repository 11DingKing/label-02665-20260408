"""自定义异常类 - 统一异常体系"""


class BidAnalyzerError(Exception):
    """标书分析系统基础异常"""

    def __init__(self, message: str, detail: str = ""):
        self.message = message
        self.detail = detail
        super().__init__(self.message)


class PDFParseError(BidAnalyzerError):
    """PDF 解析异常"""
    pass


class OCRError(BidAnalyzerError):
    """OCR 识别异常"""
    pass


class TextAnalysisError(BidAnalyzerError):
    """文本分析异常"""
    pass


class APIConnectionError(BidAnalyzerError):
    """API 连接异常"""
    pass


class APIRateLimitError(APIConnectionError):
    """API 限流异常"""
    pass


class ConfigError(BidAnalyzerError):
    """配置异常"""
    pass


class FileNotFoundError_(BidAnalyzerError):
    """文件未找到异常"""
    pass


class InvalidFileError(BidAnalyzerError):
    """无效文件异常"""
    pass
