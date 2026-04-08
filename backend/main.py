"""标书分析系统 - 主入口

商业级标书分析系统，支持 300+ 页 PDF 招标文档的解析、OCR 识别和智能分析。

Usage:
    python main.py analyze <pdf_path>          # 分析标书
    python main.py analyze <pdf_path> --no-ocr # 跳过 OCR
    python main.py check                       # 检查系统状态
"""
import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.table import Table

from configs.settings import get_settings
from utils.exceptions import BidAnalyzerError
from utils.logger import setup_logger, get_logger

console = Console()
logger = get_logger("main")

# ── 性能配置（可通过环境变量覆盖） ──
# OCR_WORKERS / LLM_WORKERS / PDF_BATCH_SIZE 从 Settings 读取


def check_system() -> bool:
    """检查系统依赖和配置状态"""
    settings = get_settings()
    table = Table(title="系统状态检查")
    table.add_column("组件", style="cyan")
    table.add_column("状态", style="green")
    table.add_column("说明")

    # 检查 API Key
    api_ok = bool(settings.deepseek_api_key)
    table.add_row(
        "DeepSeek API",
        "[green]✓[/green]" if api_ok else "[red]✗[/red]",
        "已配置" if api_ok else "未设置 DEEPSEEK_API_KEY",
    )

    # 检查 PyMuPDF
    try:
        import fitz
        table.add_row("PyMuPDF", "[green]✓[/green]", f"v{fitz.version[0]}")
    except ImportError:
        table.add_row("PyMuPDF", "[red]✗[/red]", "未安装")

    # 检查 PaddleOCR
    try:
        from paddleocr import PaddleOCR
        table.add_row("PaddleOCR", "[green]✓[/green]", "已安装")
    except Exception:
        table.add_row("PaddleOCR", "[yellow]△[/yellow]", "未安装（OCR 功能不可用）")

    # 检查 LangChain
    try:
        import langchain_text_splitters
        table.add_row("LangChain", "[green]✓[/green]", "已安装")
    except ImportError:
        table.add_row("LangChain", "[red]✗[/red]", "未安装")

    # 检查目录
    table.add_row("日志目录", "[green]✓[/green]", str(settings.log_dir))
    table.add_row("输出目录", "[green]✓[/green]", str(settings.output_dir))

    console.print(table)

    if api_ok:
        console.print("\n[cyan]正在检查 API 连接...[/cyan]")
        from api_integration import DeepSeekClient
        client = DeepSeekClient()
        if client.health_check():
            console.print("[green]API 连接正常[/green]")
        else:
            console.print("[red]API 连接失败，请检查网络和 API Key[/red]")

    return api_ok


def _ocr_single_page(parser, ocr, pdf_path: str, page_num: int) -> tuple[int, str]:
    """OCR 单页处理（供线程池调用）

    Args:
        parser: PDFParser 实例
        ocr: OCRProcessor 实例
        pdf_path: PDF 文件路径
        page_num: 页码

    Returns:
        (page_num, ocr_text) 元组
    """
    try:
        img_data = parser.extract_page_image(pdf_path, page_num)
        ocr_text = ocr.recognize(img_data)
        return page_num, ocr_text
    except Exception as e:
        logger.warning(f"第 {page_num} 页 OCR 失败: {e}")
        return page_num, ""


def _llm_analyze_chunk(analyzer, chunk, analysis_type: str):
    """LLM 分析单个文本块（供线程池调用）"""
    return analyzer.analyze_chunk(chunk, analysis_type)


def _parse_pdf(pdf_path: str):
    """解析 PDF 文件

    Args:
        pdf_path: PDF 文件路径

    Returns:
        PDF 文档对象
    """
    from pdf_parsing import PDFParser
    parser = PDFParser()
    pdf_doc = parser.parse(pdf_path)

    console.print(f"  总页数: {pdf_doc.total_pages}")
    console.print(f"  文件大小: {pdf_doc.file_size_mb:.1f} MB")
    console.print(f"  需要 OCR 的页数: {len(pdf_doc.ocr_needed_pages)}")

    return pdf_doc


def _process_ocr(pdf_doc, pdf_path: str, skip_ocr: bool, max_workers: int):
    """处理 OCR 识别

    Args:
        pdf_doc: PDF 文档对象
        pdf_path: PDF 文件路径
        skip_ocr: 是否跳过 OCR
        max_workers: 最大线程数
    """
    ocr_pages = pdf_doc.ocr_needed_pages
    if ocr_pages and not skip_ocr:
        console.print(f"\n[bold]Step 2/4: OCR 识别[/bold] ({len(ocr_pages)} 页, {max_workers} 线程并发)")
        try:
            from pdf_parsing import PDFParser
            from ocr_processing import OCRProcessor
            parser = PDFParser()
            ocr = OCRProcessor()
            with Progress(
                SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
                BarColumn(), TextColumn("{task.completed}/{task.total}"),
            ) as progress:
                task = progress.add_task("OCR 识别中...", total=len(ocr_pages))
                # 使用线程池并发处理 OCR
                with ThreadPoolExecutor(max_workers=max_workers) as executor:
                    futures = {
                        executor.submit(_ocr_single_page, parser, ocr, pdf_path, pn): pn
                        for pn in ocr_pages
                    }
                    for future in as_completed(futures):
                        page_num, ocr_text = future.result()
                        page = pdf_doc.pages[page_num - 1]
                        if ocr_text:
                            page.text = ocr_text
                            page.needs_ocr = False
                        progress.advance(task)
        except Exception as e:
            console.print(f"  [yellow]OCR 处理跳过: {e}[/yellow]")
    else:
        console.print("\n[bold]Step 2/4: OCR 识别[/bold] [dim]跳过[/dim]")


def _analyze_with_llm(pdf_doc, pdf_path: str, max_workers: int):
    """使用 LLM 分析文本

    Args:
        pdf_doc: PDF 文档对象
        pdf_path: PDF 文件路径
        max_workers: 最大线程数

    Returns:
        (summary_results, requirement_results, criteria_results) 元组
    """
    from text_analysis import TextSplitter, TextAnalyzer
    from api_integration import DeepSeekClient

    splitter = TextSplitter()
    full_text = pdf_doc.full_text
    chunks = splitter.split(full_text, metadata={"source": pdf_path})
    console.print(f"  文本块数: {len(chunks)}")

    client = DeepSeekClient()

    summary_results = []
    requirement_results = []
    criteria_results = []

    if not client._client:
        console.print("  [yellow]DeepSeek API 未配置，跳过 AI 分析[/yellow]")
        console.print("  [dim]提示: 设置 DEEPSEEK_API_KEY 环境变量以启用 AI 分析功能[/dim]")
    else:
        analyzer = TextAnalyzer(client)
        summary_chunks = chunks[:3] if len(chunks) > 3 else chunks

        # 并发执行三类分析任务，各自独立捕获异常
        console.print(f"  [cyan]启动 LLM 并发分析 ({max_workers} 线程)...[/cyan]")
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_summary = executor.submit(analyzer.summarize, summary_chunks)
            future_requirements = executor.submit(analyzer.extract_requirements, chunks)
            future_criteria = executor.submit(analyzer.extract_criteria, chunks)

            # 独立捕获每个 future 的异常
            try:
                summary_results = future_summary.result()
            except Exception as e:
                logger.warning(f"摘要分析失败: {e}")
                summary_results = []

            try:
                requirement_results = future_requirements.result()
            except Exception as e:
                logger.warning(f"需求提取失败: {e}")
                requirement_results = []

            try:
                criteria_results = future_criteria.result()
            except Exception as e:
                logger.warning(f"评分标准提取失败: {e}")
                criteria_results = []

        console.print(f"  摘要: {sum(1 for r in summary_results if r.success)} 条")
        console.print(f"  需求: {sum(1 for r in requirement_results if r.success)} 条")
        console.print(f"  评分标准: {sum(1 for r in criteria_results if r.success)} 条")

    return summary_results, requirement_results, criteria_results


def _generate_report(pdf_path: str, pdf_doc, summary_results, requirement_results, criteria_results, output_format: str):
    """生成分析报告

    Args:
        pdf_path: PDF 文件路径
        pdf_doc: PDF 文档对象
        summary_results: 摘要分析结果
        requirement_results: 需求提取结果
        criteria_results: 评分标准提取结果
        output_format: 输出格式 (json/markdown/both)
    """
    from data_processing import ReportGenerator
    generator = ReportGenerator()
    report = generator.generate(
        file_name=Path(pdf_path).name,
        total_pages=pdf_doc.total_pages,
        summary_results=summary_results,
        requirement_results=requirement_results,
        criteria_results=criteria_results,
    )

    if output_format in ("json", "both"):
        json_path = generator.export_json(report)
        console.print(f"  JSON 报告: {json_path}")

    if output_format in ("markdown", "both"):
        md_path = generator.export_markdown(report)
        console.print(f"  Markdown 报告: {md_path}")


def analyze_pdf(pdf_path: str, skip_ocr: bool = False, output_format: str = "both", max_workers: int = 4) -> None:
    """执行标书分析主流程

    性能优化策略（针对 300+ 页大型 PDF）：
    - PDF 解析：流式逐页处理，避免一次性加载全部页面到内存
    - OCR 识别：多线程并发处理（默认 4 线程），显著提升扫描页处理速度
    - LLM 分析：并发请求（默认 4 线程），平衡速度与限流风险
    - 内存管理：及时释放 PDF 页面对象和图片数据

    Args:
        pdf_path: PDF 文件路径
        skip_ocr: 是否跳过 OCR
        output_format: 输出格式 (json/markdown/both)
        max_workers: 最大线程数（默认 4），用于 OCR 和 LLM 分析的线程池
    """
    settings = get_settings()
    start_time = time.time()

    console.print(Panel(
        f"[cyan]标书分析系统 v{settings.app_version}[/cyan]\n"
        f"文件: {pdf_path}",
        title="开始分析",
    ))

    # Step 1: PDF 解析
    console.print("\n[bold]Step 1/4: PDF 解析[/bold]")
    pdf_doc = _parse_pdf(pdf_path)

    # Step 2: OCR 处理（多线程并发）
    _process_ocr(pdf_doc, pdf_path, skip_ocr, max_workers)

    # Step 3: 文本分割与 LLM 分析（并发请求）
    console.print("\n[bold]Step 3/4: 文本分析[/bold]")
    summary_results, requirement_results, criteria_results = _analyze_with_llm(pdf_doc, pdf_path, max_workers)

    # Step 4: 生成报告
    console.print("\n[bold]Step 4/4: 生成报告[/bold]")
    _generate_report(pdf_path, pdf_doc, summary_results, requirement_results, criteria_results, output_format)

    elapsed = time.time() - start_time
    console.print(Panel(
        f"[green]分析完成[/green]\n"
        f"耗时: {elapsed:.1f} 秒 | 页数: {pdf_doc.total_pages} | 文本块: {len(summary_results) + len(requirement_results) + len(criteria_results)}",
        title="完成",
    ))


def main():
    """CLI 入口"""
    arg_parser = argparse.ArgumentParser(
        description="商业级标书分析系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = arg_parser.add_subparsers(dest="command", help="可用命令")

    # analyze 子命令
    analyze_parser = subparsers.add_parser("analyze", help="分析标书 PDF")
    analyze_parser.add_argument("pdf_path", help="PDF 文件路径")
    analyze_parser.add_argument("--no-ocr", action="store_true", help="跳过 OCR 处理")
    analyze_parser.add_argument(
        "--format", choices=["json", "markdown", "both"],
        default="both", help="输出格式 (默认: both)",
    )
    analyze_parser.add_argument(
        "--max-workers", type=int, default=4,
        help="最大线程数 (默认: 4)",
    )

    # check 子命令
    subparsers.add_parser("check", help="检查系统状态")

    args = arg_parser.parse_args()

    # 初始化
    settings = get_settings()
    setup_logger(settings.log_dir, settings.log_level)

    if args.command == "check":
        check_system()
    elif args.command == "analyze":
        analyze_pdf(args.pdf_path, skip_ocr=args.no_ocr, output_format=args.format, max_workers=args.max_workers)
    else:
        arg_parser.print_help()


if __name__ == "__main__":
    try:
        main()
    except BidAnalyzerError as e:
        # 业务异常：友好提示，不输出 traceback
        console.print(f"\n[red]错误: {e.message}[/red]")
        if e.detail:
            console.print(f"[dim]详情: {e.detail}[/dim]")
        logger.error(f"{type(e).__name__}: {e.message}")
        sys.exit(1)
    except KeyboardInterrupt:
        console.print("\n[yellow]用户中断操作[/yellow]")
        sys.exit(130)
    except Exception as e:
        # 未预期异常：友好提示 + 日志记录完整堆栈
        console.print(f"\n[red]系统错误: {e}[/red]")
        console.print("[dim]请查看日志文件获取详细信息，或使用 --help 查看帮助[/dim]")
        logger.exception(f"未处理异常: {e}")
        sys.exit(1)
