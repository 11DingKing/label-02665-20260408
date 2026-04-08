"""标书分析系统 - REST API 服务

基于 FastAPI 实现的 RESTful API，提供 HTTP 接口供前端或第三方系统对接。

Usage:
    python api_server.py                    # 启动 API 服务（默认 8000 端口）
    uvicorn api_server:app --host 0.0.0.0   # 生产部署
"""
import shutil
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.responses import JSONResponse

from configs.settings import get_settings
from utils.exceptions import (
    BidAnalyzerError, InvalidFileError, PDFParseError,
    APIConnectionError, APIRateLimitError, OCRError,
)
from utils.logger import setup_logger, get_logger
from utils.task_state import TaskState, TaskStatus, TaskPhase

settings = get_settings()
setup_logger(settings.log_dir, settings.log_level)
logger = get_logger("api_server")

app = FastAPI(
    title="标书分析系统 API",
    description="商业级标书分析系统 RESTful API，支持 PDF 上传、解析、OCR、LLM 分析和报告生成。",
    version=settings.app_version,
)

# 任务存储（生产环境应替换为数据库）
_tasks: dict[str, TaskState] = {}
_reports: dict[str, dict] = {}
_executor = ThreadPoolExecutor(max_workers=2)


@app.exception_handler(BidAnalyzerError)
async def bid_analyzer_error_handler(request, exc: BidAnalyzerError):
    """统一业务异常处理"""
    return JSONResponse(
        status_code=400,
        content={"detail": exc.message, "error_type": type(exc).__name__},
    )


@app.get("/health")
async def health_check():
    """健康检查"""
    from api_integration import DeepSeekClient

    api_ok = bool(settings.deepseek_api_key)
    pymupdf_ok = False
    try:
        import fitz
        pymupdf_ok = True
    except ImportError:
        pass

    return {
        "status": "ok",
        "version": settings.app_version,
        "components": {
            "deepseek_api": "configured" if api_ok else "not_configured",
            "pymupdf": "installed" if pymupdf_ok else "missing",
        },
    }


def _run_analysis(task_id: str, file_path: str, skip_ocr: bool, output_format: str):
    """后台执行分析任务（含状态机驱动和降级策略）"""
    state = _tasks[task_id]
    state.transition(TaskStatus.PROCESSING)
    has_degradation = False

    try:
        # ── Phase 1: PDF 解析 ──
        state.enter_phase(TaskPhase.PDF_PARSING, "正在解析 PDF 文档...")
        from pdf_parsing import PDFParser
        parser = PDFParser()
        pdf_doc = parser.parse(file_path)
        state.total_pages = pdf_doc.total_pages
        state.file_size_mb = pdf_doc.file_size_mb

        # ── Phase 2: OCR 处理（含降级） ──
        state.enter_phase(TaskPhase.OCR_PROCESSING, "正在进行 OCR 识别...")
        ocr_pages = pdf_doc.ocr_needed_pages
        if ocr_pages and not skip_ocr:
            try:
                from ocr_processing import OCRProcessor
                ocr = OCRProcessor()
                for page_num in ocr_pages:
                    try:
                        img_data = parser.extract_page_image(file_path, page_num)
                        ocr_text = ocr.recognize(img_data)
                        if ocr_text:
                            pdf_doc.pages[page_num - 1].text = ocr_text
                            pdf_doc.pages[page_num - 1].needs_ocr = False
                            state.ocr_success_pages += 1
                        else:
                            state.ocr_failed_pages += 1
                            state.record_error(
                                "ocr_processing", "EmptyResult",
                                f"第 {page_num} 页 OCR 结果为空", recovered=True,
                            )
                    except Exception as e:
                        state.ocr_failed_pages += 1
                        state.record_error(
                            "ocr_processing", type(e).__name__,
                            f"第 {page_num} 页 OCR 失败: {e}", recovered=True,
                            detail=str(e),
                        )
            except OCRError as e:
                # OCR 引擎初始化失败 → 降级：跳过所有 OCR
                has_degradation = True
                state.record_degradation(
                    phase="ocr_processing",
                    strategy="skip_all_ocr",
                    reason=f"OCR 引擎不可用: {e.message}",
                    impact=f"跳过 {len(ocr_pages)} 页扫描页的文字识别，仅使用已提取的文本",
                )
                state.record_error(
                    "ocr_processing", "OCREngineUnavailable",
                    e.message, recovered=True,
                )
            except Exception as e:
                has_degradation = True
                state.record_degradation(
                    phase="ocr_processing",
                    strategy="skip_all_ocr",
                    reason=f"OCR 处理异常: {e}",
                    impact=f"跳过 {len(ocr_pages)} 页扫描页的文字识别",
                )
                state.record_error(
                    "ocr_processing", type(e).__name__,
                    str(e), recovered=True,
                )

        # ── Phase 3: 文本分割 ──
        state.enter_phase(TaskPhase.TEXT_SPLITTING, "正在分割文本...")
        from text_analysis import TextSplitter
        splitter = TextSplitter()
        chunks = splitter.split(pdf_doc.full_text, metadata={"source": file_path})

        # ── Phase 4: LLM 分析（含限流降级） ──
        state.enter_phase(TaskPhase.LLM_ANALYSIS, "正在进行 AI 分析...")
        from text_analysis import TextAnalyzer
        from api_integration import DeepSeekClient

        client = DeepSeekClient()
        summary_results = []
        requirement_results = []
        criteria_results = []

        if client._client:
            analyzer = TextAnalyzer(client)
            summary_chunks = chunks[:3] if len(chunks) > 3 else chunks

            # 摘要分析
            try:
                summary_results = analyzer.summarize(summary_chunks)
            except APIRateLimitError as e:
                has_degradation = True
                state.record_degradation(
                    phase="llm_analysis", strategy="skip_summary",
                    reason=f"API 限流: {e.message}",
                    impact="跳过文档摘要生成",
                )
                state.record_error("llm_analysis", "APIRateLimitError", e.message, recovered=True)
            except APIConnectionError as e:
                has_degradation = True
                state.record_degradation(
                    phase="llm_analysis", strategy="skip_summary",
                    reason=f"API 连接失败: {e.message}",
                    impact="跳过文档摘要生成",
                )
                state.record_error("llm_analysis", "APIConnectionError", e.message, recovered=True)

            # 需求提取
            try:
                requirement_results = analyzer.extract_requirements(chunks)
            except (APIRateLimitError, APIConnectionError) as e:
                has_degradation = True
                state.record_degradation(
                    phase="llm_analysis", strategy="skip_requirements",
                    reason=f"API 异常: {e.message}",
                    impact="跳过招标要求提取",
                )
                state.record_error("llm_analysis", type(e).__name__, e.message, recovered=True)

            # 评分标准提取
            try:
                criteria_results = analyzer.extract_criteria(chunks)
            except (APIRateLimitError, APIConnectionError) as e:
                has_degradation = True
                state.record_degradation(
                    phase="llm_analysis", strategy="skip_criteria",
                    reason=f"API 异常: {e.message}",
                    impact="跳过评分标准提取",
                )
                state.record_error("llm_analysis", type(e).__name__, e.message, recovered=True)
        else:
            has_degradation = True
            state.record_degradation(
                phase="llm_analysis", strategy="skip_all_llm",
                reason="DeepSeek API 未配置",
                impact="跳过所有 AI 分析，仅输出 PDF 解析和文本分割结果",
            )

        # ── Phase 5: 报告生成 ──
        state.enter_phase(TaskPhase.REPORT_GENERATION, "正在生成报告...")
        from data_processing import ReportGenerator
        generator = ReportGenerator()
        report = generator.generate(
            file_name=state.file_name,
            total_pages=pdf_doc.total_pages,
            summary_results=summary_results,
            requirement_results=requirement_results,
            criteria_results=criteria_results,
        )

        if output_format in ("json", "both"):
            generator.export_json(report, f"report_{task_id}.json")
        if output_format in ("markdown", "both"):
            generator.export_markdown(report, f"report_{task_id}.md")

        # ── 完成 ──
        state.enter_phase(TaskPhase.DONE, "分析完成")
        state.summary_count = sum(1 for r in summary_results if r.success)
        state.requirement_count = sum(1 for r in requirement_results if r.success)
        state.criteria_count = sum(1 for r in criteria_results if r.success)
        _reports[task_id] = report.to_dict()

        if has_degradation:
            state.transition(TaskStatus.PARTIAL)
        else:
            state.transition(TaskStatus.COMPLETED)

        logger.info(f"任务 {task_id} 完成，耗时 {state.elapsed_seconds}s")

    except Exception as e:
        state.final_error = str(e)
        state.record_error(state.phase.value, type(e).__name__, str(e))
        state.transition(TaskStatus.FAILED)
        logger.error(f"任务 {task_id} 失败: {e}")


@app.post("/api/v1/analyze")
async def analyze(
    file: UploadFile = File(..., description="PDF 文件"),
    skip_ocr: bool = Form(False, description="是否跳过 OCR"),
    output_format: str = Form("both", description="输出格式: json/markdown/both"),
):
    """上传 PDF 并启动分析任务"""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="请上传 PDF 文件")

    # 保存上传文件
    task_id = f"{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    upload_dir = settings.base_dir / "documents" / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    file_path = upload_dir / f"{task_id}_{file.filename}"

    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    # 创建任务状态机
    state = TaskState(task_id=task_id, file_name=file.filename)
    _tasks[task_id] = state

    # 提交后台执行
    _executor.submit(_run_analysis, task_id, str(file_path), skip_ocr, output_format)

    return {"task_id": task_id, "status": "processing", "message": "分析任务已提交"}


@app.get("/api/v1/tasks/{task_id}")
async def get_task(task_id: str):
    """查询分析任务状态（用户可见状态快照）"""
    state = _tasks.get(task_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    return state.to_user_status()


@app.get("/api/v1/tasks/{task_id}/detail")
async def get_task_detail(task_id: str):
    """查询任务详细状态（含阶段耗时、错误指标、降级记录）"""
    state = _tasks.get(task_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    return state.to_detail_dict()


@app.get("/api/v1/reports/{task_id}")
async def get_report(task_id: str):
    """获取分析报告"""
    state = _tasks.get(task_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    if state.status not in (TaskStatus.COMPLETED, TaskStatus.PARTIAL):
        raise HTTPException(
            status_code=400,
            detail=f"任务尚未完成，当前状态: {state.status.value} ({state.phase_message})",
        )
    return _reports.get(task_id, {})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
