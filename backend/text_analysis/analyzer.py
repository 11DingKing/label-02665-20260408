"""文本分析器 - 调用 DeepSeek API 进行招标文档结构化分析"""
import json
from dataclasses import dataclass, field
from typing import Optional

from configs.prompts import (
    EXTRACT_REQUIREMENTS_PROMPT,
    EXTRACT_CRITERIA_PROMPT,
    SUMMARIZE_PROMPT,
    ANALYZE_SECTION_PROMPT,
)
from text_analysis.splitter import TextChunk
from utils.exceptions import TextAnalysisError
from utils.logger import get_logger

logger = get_logger("text_analysis")


@dataclass
class AnalysisResult:
    """分析结果"""
    chunk_index: int
    analysis_type: str
    raw_response: str
    parsed_data: dict = field(default_factory=dict)
    success: bool = True
    error_message: str = ""


class TextAnalyzer:
    """招标文档文本分析器

    功能：
    - 提取招标要求
    - 提取评分标准
    - 生成文档摘要
    - 章节分析
    """

    def __init__(self, api_client):
        """
        Args:
            api_client: DeepSeekClient 实例
        """
        self.api_client = api_client

    def analyze_chunk(self, chunk: TextChunk, analysis_type: str = "section") -> AnalysisResult:
        """分析单个文本块

        Args:
            chunk: 文本块
            analysis_type: 分析类型 (requirements/criteria/summary/section)

        Returns:
            AnalysisResult
        """
        prompt_map = {
            "requirements": EXTRACT_REQUIREMENTS_PROMPT,
            "criteria": EXTRACT_CRITERIA_PROMPT,
            "summary": SUMMARIZE_PROMPT,
            "section": ANALYZE_SECTION_PROMPT,
        }

        template = prompt_map.get(analysis_type)
        if not template:
            raise TextAnalysisError(f"不支持的分析类型: {analysis_type}")

        prompt = template.format(content=chunk.content)

        try:
            response = self.api_client.chat(prompt)
            parsed = self._parse_json_response(response)
            logger.info(f"块 {chunk.index} ({analysis_type}) 分析完成")
            return AnalysisResult(
                chunk_index=chunk.index,
                analysis_type=analysis_type,
                raw_response=response,
                parsed_data=parsed,
            )
        except Exception as e:
            logger.error(f"块 {chunk.index} 分析失败: {e}")
            return AnalysisResult(
                chunk_index=chunk.index,
                analysis_type=analysis_type,
                raw_response="",
                success=False,
                error_message=str(e),
            )

    def extract_requirements(self, chunks: list[TextChunk]) -> list[AnalysisResult]:
        """从多个文本块中提取招标要求"""
        logger.info(f"开始提取招标要求，共 {len(chunks)} 个块")
        return [self.analyze_chunk(c, "requirements") for c in chunks]

    def extract_criteria(self, chunks: list[TextChunk]) -> list[AnalysisResult]:
        """从多个文本块中提取评分标准"""
        logger.info(f"开始提取评分标准，共 {len(chunks)} 个块")
        return [self.analyze_chunk(c, "criteria") for c in chunks]

    def summarize(self, chunks: list[TextChunk]) -> list[AnalysisResult]:
        """生成文档摘要"""
        logger.info(f"开始生成摘要，共 {len(chunks)} 个块")
        return [self.analyze_chunk(c, "summary") for c in chunks]

    def _parse_json_response(self, response: str) -> dict:
        """尝试从 LLM 响应中解析 JSON"""
        # 尝试直接解析
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            pass

        # 尝试提取 ```json ... ``` 代码块
        import re
        json_match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", response, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass

        # 降级：返回原始文本
        return {"raw_text": response}
