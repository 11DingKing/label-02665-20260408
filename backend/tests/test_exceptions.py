"""异常体系测试"""
import pytest
from utils.exceptions import (
    BidAnalyzerError,
    PDFParseError,
    OCRError,
    TextAnalysisError,
    APIConnectionError,
    APIRateLimitError,
    ConfigError,
    InvalidFileError,
)


class TestExceptionHierarchy:
    def test_base_exception(self):
        e = BidAnalyzerError("test error", detail="detail info")
        assert e.message == "test error"
        assert e.detail == "detail info"
        assert str(e) == "test error"

    def test_pdf_parse_error_inherits(self):
        e = PDFParseError("pdf error")
        assert isinstance(e, BidAnalyzerError)
        assert isinstance(e, Exception)

    def test_ocr_error_inherits(self):
        assert issubclass(OCRError, BidAnalyzerError)

    def test_api_rate_limit_inherits_from_connection(self):
        """APIRateLimitError 应继承自 APIConnectionError"""
        e = APIRateLimitError("rate limited")
        assert isinstance(e, APIConnectionError)
        assert isinstance(e, BidAnalyzerError)

    def test_all_exceptions_catchable(self):
        """所有自定义异常都应能被 BidAnalyzerError 捕获"""
        exceptions = [
            PDFParseError("a"),
            OCRError("b"),
            TextAnalysisError("c"),
            APIConnectionError("d"),
            APIRateLimitError("e"),
            ConfigError("f"),
            InvalidFileError("g"),
        ]
        for exc in exceptions:
            with pytest.raises(BidAnalyzerError):
                raise exc

    def test_default_detail_empty(self):
        e = PDFParseError("msg")
        assert e.detail == ""
