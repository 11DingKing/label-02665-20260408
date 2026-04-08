"""文本分析器测试 - 使用 mock API 客户端"""
import json
import pytest
from unittest.mock import MagicMock

from text_analysis.analyzer import TextAnalyzer, AnalysisResult
from text_analysis.splitter import TextChunk
from utils.exceptions import TextAnalysisError


class TestAnalysisResult:
    def test_default_values(self):
        r = AnalysisResult(chunk_index=0, analysis_type="summary", raw_response="test")
        assert r.success is True
        assert r.error_message == ""
        assert r.parsed_data == {}

    def test_failed_result(self):
        r = AnalysisResult(
            chunk_index=1, analysis_type="requirements",
            raw_response="", success=False, error_message="API error",
        )
        assert r.success is False
        assert r.error_message == "API error"


class TestTextAnalyzer:
    def test_analyze_chunk_requirements(self, mock_deepseek_client, sample_text_chunks):
        analyzer = TextAnalyzer(mock_deepseek_client)
        result = analyzer.analyze_chunk(sample_text_chunks[0], "requirements")
        assert result.success is True
        assert result.analysis_type == "requirements"
        assert result.chunk_index == 0
        mock_deepseek_client.chat.assert_called_once()

    def test_analyze_chunk_criteria(self, mock_deepseek_client, sample_text_chunks):
        mock_deepseek_client.chat.return_value = json.dumps({
            "criteria": [{"name": "技术分", "weight": 60, "description": "技术方案评分"}]
        })
        analyzer = TextAnalyzer(mock_deepseek_client)
        result = analyzer.analyze_chunk(sample_text_chunks[0], "criteria")
        assert result.success is True
        assert "criteria" in result.parsed_data

    def test_analyze_chunk_summary(self, mock_deepseek_client, sample_text_chunks):
        mock_deepseek_client.chat.return_value = json.dumps({
            "project_name": "测试项目", "scope": "系统开发"
        })
        analyzer = TextAnalyzer(mock_deepseek_client)
        result = analyzer.analyze_chunk(sample_text_chunks[0], "summary")
        assert result.success is True

    def test_analyze_chunk_section(self, mock_deepseek_client, sample_text_chunks):
        mock_deepseek_client.chat.return_value = json.dumps({
            "section_title": "概述", "key_points": ["要点1"]
        })
        analyzer = TextAnalyzer(mock_deepseek_client)
        result = analyzer.analyze_chunk(sample_text_chunks[0], "section")
        assert result.success is True

    def test_analyze_chunk_invalid_type(self, mock_deepseek_client, sample_text_chunks):
        analyzer = TextAnalyzer(mock_deepseek_client)
        with pytest.raises(TextAnalysisError, match="不支持的分析类型"):
            analyzer.analyze_chunk(sample_text_chunks[0], "invalid_type")

    def test_analyze_chunk_api_failure(self, sample_text_chunks):
        """API 调用失败时应返回 success=False 的结果"""
        client = MagicMock()
        client.chat.side_effect = Exception("Connection timeout")
        analyzer = TextAnalyzer(client)
        result = analyzer.analyze_chunk(sample_text_chunks[0], "summary")
        assert result.success is False
        assert "Connection timeout" in result.error_message

    def test_extract_requirements(self, mock_deepseek_client, sample_text_chunks):
        analyzer = TextAnalyzer(mock_deepseek_client)
        results = analyzer.extract_requirements(sample_text_chunks)
        assert len(results) == 3
        assert all(r.analysis_type == "requirements" for r in results)

    def test_extract_criteria(self, mock_deepseek_client, sample_text_chunks):
        analyzer = TextAnalyzer(mock_deepseek_client)
        results = analyzer.extract_criteria(sample_text_chunks)
        assert len(results) == 3
        assert all(r.analysis_type == "criteria" for r in results)

    def test_summarize(self, mock_deepseek_client, sample_text_chunks):
        analyzer = TextAnalyzer(mock_deepseek_client)
        results = analyzer.summarize(sample_text_chunks)
        assert len(results) == 3
        assert all(r.analysis_type == "summary" for r in results)

    def test_parse_json_direct(self, mock_deepseek_client):
        analyzer = TextAnalyzer(mock_deepseek_client)
        data = {"key": "value"}
        result = analyzer._parse_json_response(json.dumps(data))
        assert result == data

    def test_parse_json_code_block(self, mock_deepseek_client):
        analyzer = TextAnalyzer(mock_deepseek_client)
        response = '```json\n{"key": "value"}\n```'
        result = analyzer._parse_json_response(response)
        assert result == {"key": "value"}

    def test_parse_json_fallback(self, mock_deepseek_client):
        analyzer = TextAnalyzer(mock_deepseek_client)
        result = analyzer._parse_json_response("not json at all")
        assert "raw_text" in result
        assert result["raw_text"] == "not json at all"

    def test_parse_json_code_block_no_lang(self, mock_deepseek_client):
        analyzer = TextAnalyzer(mock_deepseek_client)
        response = '```\n{"key": "value"}\n```'
        result = analyzer._parse_json_response(response)
        assert result == {"key": "value"}
