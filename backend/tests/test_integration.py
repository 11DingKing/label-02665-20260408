"""集成测试 - 端到端流程验证（使用 mock API）"""
import json
import pytest
from unittest.mock import MagicMock
from pathlib import Path

from pdf_parsing.parser import PDFParser
from text_analysis.splitter import TextSplitter
from text_analysis.analyzer import TextAnalyzer
from data_processing.report_generator import ReportGenerator


class TestEndToEndPipeline:
    """端到端集成测试：PDF解析 -> 文本分割 -> 分析 -> 报告生成"""

    def test_full_pipeline(self, sample_pdf, tmp_output_dir):
        # Step 1: PDF 解析
        parser = PDFParser()
        pdf_doc = parser.parse(str(sample_pdf))
        assert pdf_doc.total_pages == 3
        assert len(pdf_doc.pages) == 3

        # Step 2: 文本分割
        splitter = TextSplitter(chunk_size=500, chunk_overlap=50)
        full_text = pdf_doc.full_text
        chunks = splitter.split(full_text)
        assert len(chunks) >= 1

        # Step 3: 使用 mock API 分析
        mock_client = MagicMock()
        mock_client.chat.return_value = json.dumps({
            "requirements": ["要求1"],
            "technical_specs": ["规格1"],
            "qualifications": ["资质1"],
        })
        analyzer = TextAnalyzer(mock_client)
        summary_results = analyzer.summarize(chunks[:1])
        req_results = analyzer.extract_requirements(chunks)
        criteria_results = analyzer.extract_criteria(chunks)

        assert len(summary_results) >= 1
        assert all(r.success for r in summary_results)
        assert all(r.success for r in req_results)

        # Step 4: 生成报告
        gen = ReportGenerator(output_dir=tmp_output_dir)
        report = gen.generate(
            "sample.pdf", pdf_doc.total_pages,
            summary_results, req_results, criteria_results,
        )
        assert report.file_name == "sample.pdf"
        assert report.total_pages == 3

        # Step 5: 导出
        json_path = gen.export_json(report, "integration_test.json")
        md_path = gen.export_markdown(report, "integration_test.md")
        assert json_path.exists()
        assert md_path.exists()

        # 验证 JSON 可解析
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["file_name"] == "sample.pdf"
        assert data["total_pages"] == 3

    def test_pipeline_with_empty_pdf(self, tmp_path, tmp_output_dir):
        """空白 PDF 的处理流程"""
        import fitz
        pdf_path = tmp_path / "empty.pdf"
        doc = fitz.open()
        doc.new_page()  # 空白页
        doc.save(str(pdf_path))
        doc.close()

        parser = PDFParser()
        pdf_doc = parser.parse(str(pdf_path))
        assert pdf_doc.total_pages == 1

        splitter = TextSplitter(chunk_size=500, chunk_overlap=50)
        chunks = splitter.split(pdf_doc.full_text)
        # 空白 PDF 可能没有文本块
        assert isinstance(chunks, list)

    def test_page_image_extraction_pipeline(self, sample_pdf):
        """PDF -> 页面图片提取流程"""
        parser = PDFParser()
        pdf_doc = parser.parse(str(sample_pdf))

        for page in pdf_doc.pages:
            img = parser.extract_page_image(str(sample_pdf), page.page_number, dpi=72)
            assert isinstance(img, bytes)
            assert len(img) > 0
            assert img[:4] == b"\x89PNG"
