"""文本工具函数测试 - 全面覆盖"""
import pytest
from utils.text_utils import clean_text, truncate_text, extract_chinese_text, count_tokens


class TestCleanText:
    def test_empty_string(self):
        assert clean_text("") == ""

    def test_none_like_empty(self):
        assert clean_text("") == ""

    def test_multiple_spaces(self):
        assert clean_text("hello   world") == "hello world"

    def test_tabs_replaced(self):
        assert clean_text("hello\t\tworld") == "hello world"

    def test_mixed_whitespace(self):
        assert clean_text("  hello \t world  ") == "hello world"

    def test_multiple_newlines(self):
        result = clean_text("a\n\n\n\nb")
        assert result == "a\n\nb"

    def test_double_newline_preserved(self):
        result = clean_text("a\n\nb")
        assert result == "a\n\nb"

    def test_single_newline_preserved(self):
        result = clean_text("a\nb")
        assert result == "a\nb"

    def test_strip_whitespace(self):
        assert clean_text("  hello  ") == "hello"

    def test_chinese_text(self):
        result = clean_text("  你好   世界  ")
        assert result == "你好 世界"

    def test_five_newlines_collapsed(self):
        result = clean_text("a\n\n\n\n\nb")
        assert result == "a\n\nb"


class TestCountTokens:
    def test_english_text(self):
        count = count_tokens("hello world")
        assert count > 0

    def test_chinese_text(self):
        count = count_tokens("你好世界")
        assert count > 0

    def test_empty_text(self):
        count = count_tokens("")
        assert count == 0

    def test_long_text(self):
        text = "这是一段测试文本。" * 100
        count = count_tokens(text)
        assert count > 50


class TestTruncateText:
    def test_short_text(self):
        assert truncate_text("hello", 10) == "hello"

    def test_long_text(self):
        result = truncate_text("hello world", 8)
        assert len(result) == 8
        assert result.endswith("...")

    def test_exact_length(self):
        assert truncate_text("hello", 5) == "hello"

    def test_custom_suffix(self):
        result = truncate_text("hello world", 9, suffix="…")
        assert result.endswith("…")
        assert len(result) == 9

    def test_empty_string(self):
        assert truncate_text("", 10) == ""

    def test_chinese_truncation(self):
        text = "这是一段很长的中文文本需要截断"
        result = truncate_text(text, 10)
        assert len(result) == 10
        assert result.endswith("...")


class TestExtractChinese:
    def test_mixed_text(self):
        result = extract_chinese_text("hello你好world世界")
        assert "你好" in result
        assert "世界" in result

    def test_pure_english(self):
        result = extract_chinese_text("hello world")
        assert result.strip() == ""

    def test_pure_chinese(self):
        result = extract_chinese_text("你好世界")
        assert "你好世界" in result

    def test_chinese_with_punctuation(self):
        result = extract_chinese_text("你好，世界！")
        assert "你好" in result
        assert "世界" in result

    def test_empty_string(self):
        assert extract_chinese_text("") == ""
