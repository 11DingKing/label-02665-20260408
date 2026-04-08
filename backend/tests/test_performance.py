"""性能测试 - 验证 300+ 页大型 PDF 的处理能力

测试内容：
- 300/500 页 PDF 生成与解析性能基准
- 内存占用监控
- 文本分割大文本性能
- 并发 OCR/LLM 模拟压力
- 各阶段耗时统计
"""
import gc
import os
import sys
import time
import threading
from pathlib import Path
from unittest.mock import MagicMock, patch

import fitz
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pdf_parsing.parser import PDFParser, PDFDocument
from text_analysis.splitter import TextSplitter
from text_analysis.analyzer import TextAnalyzer
from data_processing.report_generator import ReportGenerator


# ── 辅助函数 ──

def get_memory_mb() -> float:
    """获取当前进程内存占用 (MB)"""
    try:
        import resource
        # macOS/Linux: maxrss 单位不同
        usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if sys.platform == "darwin":
            return usage / (1024 * 1024)  # macOS: bytes
        return usage / 1024  # Linux: KB
    except Exception:
        return 0.0


def generate_large_pdf(path: Path, num_pages: int) -> Path:
    """生成指定页数的测试 PDF（含真实中文内容）"""
    doc = fitz.open()
    # 模拟真实招标文档的章节内容
    sections = [
        "第一章 招标公告\n本项目为智慧城市数据中台建设项目，预算金额壹仟捌佰万元。",
        "第二章 投标人须知\n投标人须为中华人民共和国境内注册的独立法人。",
        "第三章 技术要求\n系统采用微服务架构设计，支持容器化部署。",
        "第四章 评分标准\n本项目采用综合评分法，总分100分。技术部分60分。",
        "第五章 商务条款\n合同价格为固定总价，包含完成本项目所需的全部费用。",
        "第六章 合同条款\n质保期为系统终验通过后二十四个月。",
        "附录 资质要求\n投标人须具备信息系统集成及服务二级及以上资质。",
    ]
    for i in range(num_pages):
        page = doc.new_page(width=595, height=842)
        section = sections[i % len(sections)]
        content = f"第 {i + 1} 页 / 共 {num_pages} 页\n\n{section}\n\n"
        # 填充更多文本使每页内容更真实
        content += f"本页为第{i + 1}页内容。" * 20
        text_rect = fitz.Rect(56, 56, 539, 786)
        page.insert_textbox(text_rect, content, fontname="china-s", fontsize=10.5)
    doc.save(str(path))
    doc.close()
    return path


# ── 性能基准数据类 ──

class PerfResult:
    """性能测试结果"""
    def __init__(self, name: str):
        self.name = name
        self.elapsed: float = 0
        self.pages: int = 0
        self.memory_before_mb: float = 0
        self.memory_after_mb: float = 0
        self.extra: dict = {}

    @property
    def pages_per_second(self) -> float:
        return self.pages / self.elapsed if self.elapsed > 0 else 0

    @property
    def memory_delta_mb(self) -> float:
        return self.memory_after_mb - self.memory_before_mb

    def __str__(self) -> str:
        parts = [
            f"[{self.name}]",
            f"耗时: {self.elapsed:.2f}s",
            f"页数: {self.pages}",
            f"速度: {self.pages_per_second:.1f} 页/秒",
            f"内存增量: {self.memory_delta_mb:.1f} MB",
        ]
        for k, v in self.extra.items():
            parts.append(f"{k}: {v}")
        return " | ".join(parts)


# ── Fixtures ──

@pytest.fixture(scope="module")
def pdf_300(tmp_path_factory):
    """生成 300 页测试 PDF"""
    path = tmp_path_factory.mktemp("perf") / "test_300pages.pdf"
    return generate_large_pdf(path, 300)


@pytest.fixture(scope="module")
def pdf_500(tmp_path_factory):
    """生成 500 页测试 PDF"""
    path = tmp_path_factory.mktemp("perf") / "test_500pages.pdf"
    return generate_large_pdf(path, 500)


# ── 测试类 ──

class TestPDFParsingPerformance:
    """PDF 解析性能基准测试"""

    def test_parse_300_pages(self, pdf_300):
        """300 页 PDF 解析性能基准"""
        parser = PDFParser()
        result = PerfResult("PDF解析-300页")
        result.pages = 300
        result.memory_before_mb = get_memory_mb()

        start = time.time()
        pdf_doc = parser.parse(str(pdf_300))
        result.elapsed = time.time() - start
        result.memory_after_mb = get_memory_mb()

        print(f"\n{result}")

        assert pdf_doc.total_pages == 300
        assert len(pdf_doc.pages) == 300
        # 性能断言：300 页应在 30 秒内完成解析
        assert result.elapsed < 30, f"300 页解析耗时 {result.elapsed:.1f}s，超过 30s 阈值"
        # 每页应有文本内容
        non_empty = sum(1 for p in pdf_doc.pages if p.text.strip())
        assert non_empty == 300, f"仅 {non_empty}/300 页有文本"

    def test_parse_500_pages(self, pdf_500):
        """500 页 PDF 解析性能基准"""
        parser = PDFParser()
        result = PerfResult("PDF解析-500页")
        result.pages = 500
        result.memory_before_mb = get_memory_mb()

        start = time.time()
        pdf_doc = parser.parse(str(pdf_500))
        result.elapsed = time.time() - start
        result.memory_after_mb = get_memory_mb()

        print(f"\n{result}")

        assert pdf_doc.total_pages == 500
        assert len(pdf_doc.pages) == 500
        # 性能断言：500 页应在 60 秒内完成解析
        assert result.elapsed < 60, f"500 页解析耗时 {result.elapsed:.1f}s，超过 60s 阈值"

    def test_parse_300_memory_efficiency(self, pdf_300):
        """300 页 PDF 解析内存效率测试"""
        gc.collect()
        mem_before = get_memory_mb()

        parser = PDFParser()
        pdf_doc = parser.parse(str(pdf_300))

        # 获取全文（触发文本拼接）
        full_text = pdf_doc.full_text
        mem_after = get_memory_mb()
        delta = mem_after - mem_before

        print(f"\n[内存效率] 300页 全文长度: {len(full_text)} 字符, 内存增量: {delta:.1f} MB")

        # 300 页 PDF 内存增量应在合理范围内（< 500 MB）
        assert delta < 500, f"内存增量 {delta:.1f} MB 超过 500 MB 阈值"
        assert len(full_text) > 0


class TestTextSplittingPerformance:
    """文本分割性能基准测试"""

    def test_split_large_text(self, pdf_300):
        """大文本分割性能"""
        parser = PDFParser()
        pdf_doc = parser.parse(str(pdf_300))
        full_text = pdf_doc.full_text

        splitter = TextSplitter(chunk_size=2000, chunk_overlap=200)
        result = PerfResult("文本分割-300页文本")
        result.pages = 300

        start = time.time()
        chunks = splitter.split(full_text)
        result.elapsed = time.time() - start
        result.extra["chunks"] = len(chunks)
        result.extra["text_length"] = len(full_text)

        print(f"\n{result}")

        assert len(chunks) > 0
        # 文本分割应在 5 秒内完成
        assert result.elapsed < 5, f"文本分割耗时 {result.elapsed:.1f}s，超过 5s 阈值"


class TestEndToEndPerformance:
    """端到端流程性能测试（Mock API）"""

    def test_full_pipeline_300_pages(self, pdf_300, tmp_path):
        """300 页完整流程性能（PDF解析 → 分割 → Mock分析 → 报告）"""
        result = PerfResult("端到端-300页")
        result.pages = 300
        result.memory_before_mb = get_memory_mb()

        start = time.time()

        # Step 1: PDF 解析
        t1 = time.time()
        parser = PDFParser()
        pdf_doc = parser.parse(str(pdf_300))
        parse_time = time.time() - t1

        # Step 2: 文本分割
        t2 = time.time()
        splitter = TextSplitter()
        chunks = splitter.split(pdf_doc.full_text)
        split_time = time.time() - t2

        # Step 3: Mock LLM 分析
        t3 = time.time()
        mock_client = MagicMock()
        mock_client.chat.return_value = '{"requirements": ["要求1"], "technical_specs": ["规格1"]}'
        analyzer = TextAnalyzer(mock_client)
        summary_results = analyzer.summarize(chunks[:3])
        req_results = analyzer.extract_requirements(chunks)
        criteria_results = analyzer.extract_criteria(chunks)
        analyze_time = time.time() - t3

        # Step 4: 报告生成
        t4 = time.time()
        gen = ReportGenerator(output_dir=tmp_path)
        report = gen.generate(
            "test_300.pdf", pdf_doc.total_pages,
            summary_results, req_results, criteria_results,
        )
        gen.export_json(report)
        gen.export_markdown(report)
        report_time = time.time() - t4

        result.elapsed = time.time() - start
        result.memory_after_mb = get_memory_mb()
        result.extra.update({
            "parse": f"{parse_time:.2f}s",
            "split": f"{split_time:.2f}s",
            "analyze(mock)": f"{analyze_time:.2f}s",
            "report": f"{report_time:.2f}s",
            "chunks": len(chunks),
        })

        print(f"\n{result}")

        assert pdf_doc.total_pages == 300
        assert len(chunks) > 0
        assert all(r.success for r in summary_results)
        assert report.total_pages == 300
        # 端到端（Mock API）应在 60 秒内完成
        assert result.elapsed < 60, f"端到端耗时 {result.elapsed:.1f}s，超过 60s 阈值"


class TestConcurrencyPerformance:
    """并发处理性能测试"""

    def test_concurrent_pdf_parsing(self, tmp_path):
        """并发解析多个 PDF"""
        # 生成 5 个 50 页 PDF
        pdfs = []
        for i in range(5):
            p = tmp_path / f"concurrent_{i}.pdf"
            generate_large_pdf(p, 50)
            pdfs.append(p)

        results = []
        errors = []

        def parse_one(pdf_path):
            try:
                parser = PDFParser()
                doc = parser.parse(str(pdf_path))
                results.append(doc.total_pages)
            except Exception as e:
                errors.append(str(e))

        start = time.time()
        threads = [threading.Thread(target=parse_one, args=(p,)) for p in pdfs]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)
        elapsed = time.time() - start

        print(f"\n[并发解析] 5x50页 耗时: {elapsed:.2f}s, 成功: {len(results)}, 失败: {len(errors)}")

        assert len(errors) == 0, f"并发解析出错: {errors}"
        assert len(results) == 5
        assert all(r == 50 for r in results)
