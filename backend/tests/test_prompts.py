"""Prompt 模板测试"""
import pytest
from configs.prompts import (
    SYSTEM_PROMPT,
    EXTRACT_REQUIREMENTS_PROMPT,
    EXTRACT_CRITERIA_PROMPT,
    SUMMARIZE_PROMPT,
    ANALYZE_SECTION_PROMPT,
)


class TestPrompts:
    def test_system_prompt_not_empty(self):
        assert len(SYSTEM_PROMPT) > 0

    def test_extract_requirements_has_placeholder(self):
        assert "{content}" in EXTRACT_REQUIREMENTS_PROMPT

    def test_extract_criteria_has_placeholder(self):
        assert "{content}" in EXTRACT_CRITERIA_PROMPT

    def test_summarize_has_placeholder(self):
        assert "{content}" in SUMMARIZE_PROMPT

    def test_analyze_section_has_placeholder(self):
        assert "{content}" in ANALYZE_SECTION_PROMPT

    def test_requirements_prompt_format(self):
        """模板应能正确格式化"""
        result = EXTRACT_REQUIREMENTS_PROMPT.format(content="测试内容")
        assert "测试内容" in result
        assert "{content}" not in result

    def test_criteria_prompt_format(self):
        result = EXTRACT_CRITERIA_PROMPT.format(content="评分标准内容")
        assert "评分标准内容" in result

    def test_summarize_prompt_format(self):
        result = SUMMARIZE_PROMPT.format(content="摘要内容")
        assert "摘要内容" in result

    def test_section_prompt_format(self):
        result = ANALYZE_SECTION_PROMPT.format(content="章节内容")
        assert "章节内容" in result

    def test_prompts_mention_json(self):
        """分析类 prompt 应要求 JSON 格式返回"""
        assert "JSON" in EXTRACT_REQUIREMENTS_PROMPT
        assert "JSON" in EXTRACT_CRITERIA_PROMPT
        assert "JSON" in ANALYZE_SECTION_PROMPT
