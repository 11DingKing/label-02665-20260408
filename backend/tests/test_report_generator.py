"""报告生成器测试"""
import json
import pytest
from pathlib import Path

from data_processing.report_generator import ReportGenerator, BidReport
from text_analysis.analyzer import AnalysisResult


class TestBidReport:
    def test_to_dict(self):
        report = BidReport(file_name="test.pdf", total_pages=10)
        d = report.to_dict()
        assert d["file_name"] == "test.pdf"
        assert d["total_pages"] == 10
        assert "created_at" in d
        assert isinstance(d["summary"], list)
        assert isinstance(d["requirements"], list)
        assert isinstance(d["criteria"], list)
        assert isinstance(d["sections"], list)

    def test_default_lists_empty(self):
        report = BidReport(file_name="test.pdf", total_pages=5)
        assert report.summary == []
        assert report.requirements == []
        assert report.criteria == []
        assert report.sections == []

    def test_created_at_format(self):
        report = BidReport(file_name="test.pdf", total_pages=1)
        # 格式: YYYY-MM-DD HH:MM:SS
        assert len(report.created_at) == 19
        assert "-" in report.created_at
        assert ":" in report.created_at


class TestReportGenerator:
    def test_generate_report(self, tmp_output_dir):
        gen = ReportGenerator(output_dir=tmp_output_dir)
        summary_results = [
            AnalysisResult(0, "summary", '{"project": "test"}', {"project": "test"}),
        ]
        req_results = [
            AnalysisResult(0, "requirements", '{}', {"requirements": ["req1"]}),
            AnalysisResult(1, "requirements", '{}', {"requirements": ["req2"]}),
        ]
        criteria_results = [
            AnalysisResult(0, "criteria", '{}', {"criteria": [{"name": "tech"}]}),
        ]
        report = gen.generate("test.pdf", 50, summary_results, req_results, criteria_results)
        assert report.file_name == "test.pdf"
        assert report.total_pages == 50
        assert len(report.summary) == 1
        assert len(report.requirements) == 2
        assert len(report.criteria) == 1

    def test_generate_skips_failed(self, tmp_output_dir):
        gen = ReportGenerator(output_dir=tmp_output_dir)
        results = [
            AnalysisResult(0, "summary", "", {}, success=True),
            AnalysisResult(1, "summary", "", {}, success=False, error_message="fail"),
        ]
        report = gen.generate("test.pdf", 10, results, [], [])
        assert len(report.summary) == 1  # 只有成功的

    def test_export_json(self, tmp_output_dir):
        gen = ReportGenerator(output_dir=tmp_output_dir)
        report = BidReport(file_name="test.pdf", total_pages=5)
        report.summary = [{"key": "value"}]
        path = gen.export_json(report, "test_report.json")
        assert path.exists()
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["file_name"] == "test.pdf"
        assert data["summary"] == [{"key": "value"}]

    def test_export_json_auto_filename(self, tmp_output_dir):
        gen = ReportGenerator(output_dir=tmp_output_dir)
        report = BidReport(file_name="test.pdf", total_pages=5)
        path = gen.export_json(report)
        assert path.exists()
        assert path.suffix == ".json"
        assert path.name.startswith("report_")

    def test_export_markdown(self, tmp_output_dir):
        gen = ReportGenerator(output_dir=tmp_output_dir)
        report = BidReport(file_name="test.pdf", total_pages=5)
        report.summary = [{"project": "测试项目"}]
        report.requirements = [{"req": "要求1"}]
        report.criteria = [{"name": "技术分"}]
        path = gen.export_markdown(report, "test_report.md")
        assert path.exists()
        content = path.read_text(encoding="utf-8")
        assert "标书分析报告" in content
        assert "test.pdf" in content
        assert "文档摘要" in content
        assert "招标要求" in content
        assert "评分标准" in content

    def test_export_markdown_auto_filename(self, tmp_output_dir):
        gen = ReportGenerator(output_dir=tmp_output_dir)
        report = BidReport(file_name="test.pdf", total_pages=5)
        path = gen.export_markdown(report)
        assert path.exists()
        assert path.suffix == ".md"

    def test_export_json_chinese_content(self, tmp_output_dir):
        """中文内容应正确保存（ensure_ascii=False）"""
        gen = ReportGenerator(output_dir=tmp_output_dir)
        report = BidReport(file_name="标书.pdf", total_pages=100)
        report.summary = [{"摘要": "这是中文摘要"}]
        path = gen.export_json(report, "chinese.json")
        content = path.read_text(encoding="utf-8")
        assert "中文摘要" in content
        assert "\\u" not in content  # 不应有 unicode 转义

    def test_output_dir_created(self, tmp_path):
        new_dir = tmp_path / "new_output"
        gen = ReportGenerator(output_dir=new_dir)
        assert new_dir.exists()
