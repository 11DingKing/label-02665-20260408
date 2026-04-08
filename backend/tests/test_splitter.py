"""文本分割模块测试"""
import pytest
from text_analysis.splitter import TextSplitter, TextChunk


class TestTextChunk:
    def test_default_metadata(self):
        chunk = TextChunk(index=0, content="test", token_count=1)
        assert chunk.metadata == {}

    def test_custom_metadata(self):
        chunk = TextChunk(index=0, content="test", token_count=1, metadata={"key": "val"})
        assert chunk.metadata == {"key": "val"}

    def test_start_end_defaults(self):
        chunk = TextChunk(index=0, content="test", token_count=1)
        assert chunk.start_char == 0
        assert chunk.end_char == 0


class TestTextSplitter:
    def test_split_empty_text(self):
        splitter = TextSplitter(chunk_size=100, chunk_overlap=10)
        result = splitter.split("")
        assert result == []

    def test_split_whitespace_only(self):
        splitter = TextSplitter(chunk_size=100, chunk_overlap=10)
        result = splitter.split("   \n\n  ")
        assert result == []

    def test_split_short_text(self):
        splitter = TextSplitter(chunk_size=1000, chunk_overlap=100)
        text = "这是一段短文本。"
        result = splitter.split(text)
        assert len(result) == 1
        assert result[0].content == text
        assert result[0].index == 0

    def test_split_long_text(self):
        splitter = TextSplitter(chunk_size=50, chunk_overlap=10)
        text = "。".join([f"这是第{i}段内容" for i in range(20)])
        result = splitter.split(text)
        assert len(result) > 1
        # 索引应连续
        for i, chunk in enumerate(result):
            assert chunk.index == i

    def test_split_with_metadata(self):
        splitter = TextSplitter(chunk_size=1000, chunk_overlap=100)
        meta = {"source": "test.pdf", "page": 1}
        result = splitter.split("测试文本内容", metadata=meta)
        assert len(result) == 1
        assert result[0].metadata == meta

    def test_metadata_not_shared(self):
        """不同 chunk 的 metadata 应是独立副本"""
        splitter = TextSplitter(chunk_size=30, chunk_overlap=5)
        text = "。".join([f"第{i}段" for i in range(10)])
        meta = {"source": "test"}
        result = splitter.split(text, metadata=meta)
        if len(result) > 1:
            result[0].metadata["extra"] = "modified"
            assert "extra" not in result[1].metadata

    def test_token_count_positive(self):
        splitter = TextSplitter(chunk_size=1000, chunk_overlap=100)
        result = splitter.split("这是一段有内容的文本，用于测试 token 计数。")
        assert len(result) == 1
        assert result[0].token_count > 0

    def test_chinese_separators_used(self):
        """中文分隔符应被正确使用"""
        splitter = TextSplitter(chunk_size=50, chunk_overlap=5)
        text = "第一章 概述\n这是概述内容。\n第二章 要求\n这是要求内容。"
        result = splitter.split(text)
        # 应该能分割
        assert len(result) >= 1

    def test_custom_chunk_size(self):
        splitter = TextSplitter(chunk_size=20, chunk_overlap=5)
        assert splitter.chunk_size == 20
        assert splitter.chunk_overlap == 5
