"""报告生成器 - 将分析结果汇总为结构化报告"""
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from text_analysis.analyzer import AnalysisResult
from utils.logger import get_logger

logger = get_logger("data_processing")


@dataclass
class BidReport:
    """标书分析报告"""
    file_name: str
    total_pages: int
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    summary: list[dict] = field(default_factory=list)
    requirements: list[dict] = field(default_factory=list)
    criteria: list[dict] = field(default_factory=list)
    sections: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "file_name": self.file_name,
            "total_pages": self.total_pages,
            "created_at": self.created_at,
            "summary": self.summary,
            "requirements": self.requirements,
            "criteria": self.criteria,
            "sections": self.sections,
        }


class ReportGenerator:
    """分析报告生成器"""

    def __init__(self, output_dir: Optional[Path] = None):
        from configs.settings import get_settings
        self.output_dir = output_dir or get_settings().output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        file_name: str,
        total_pages: int,
        summary_results: list[AnalysisResult],
        requirement_results: list[AnalysisResult],
        criteria_results: list[AnalysisResult],
    ) -> BidReport:
        """生成分析报告

        Args:
            file_name: 源文件名
            total_pages: 总页数
            summary_results: 摘要分析结果
            requirement_results: 需求分析结果
            criteria_results: 评分标准分析结果

        Returns:
            BidReport 报告对象
        """
        report = BidReport(file_name=file_name, total_pages=total_pages)

        for r in summary_results:
            if r.success:
                report.summary.append(r.parsed_data)

        for r in requirement_results:
            if r.success:
                report.requirements.append(r.parsed_data)

        for r in criteria_results:
            if r.success:
                report.criteria.append(r.parsed_data)

        logger.info(
            f"报告生成完成: 摘要 {len(report.summary)} 条, "
            f"需求 {len(report.requirements)} 条, "
            f"评分标准 {len(report.criteria)} 条"
        )
        return report

    def export_json(self, report: BidReport, filename: str = "") -> Path:
        """导出为 JSON 文件"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"report_{timestamp}.json"

        output_path = self.output_dir / filename
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report.to_dict(), f, ensure_ascii=False, indent=2)

        logger.info(f"报告已导出: {output_path}")
        return output_path

    def export_markdown(self, report: BidReport, filename: str = "") -> Path:
        """导出为 Markdown 文件"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"report_{timestamp}.md"

        lines = [
            f"# 标书分析报告",
            f"",
            f"- 文件: {report.file_name}",
            f"- 页数: {report.total_pages}",
            f"- 生成时间: {report.created_at}",
            f"",
            f"---",
            f"",
            f"## 文档摘要",
            f"",
        ]

        for item in report.summary:
            lines.append(f"```json\n{json.dumps(item, ensure_ascii=False, indent=2)}\n```\n")

        lines.extend(["## 招标要求", ""])
        for item in report.requirements:
            lines.append(f"```json\n{json.dumps(item, ensure_ascii=False, indent=2)}\n```\n")

        lines.extend(["## 评分标准", ""])
        for item in report.criteria:
            lines.append(f"```json\n{json.dumps(item, ensure_ascii=False, indent=2)}\n```\n")

        output_path = self.output_dir / filename
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        logger.info(f"Markdown 报告已导出: {output_path}")
        return output_path
