"""任务状态机测试"""
import time
import pytest

from utils.task_state import (
    TaskState, TaskStatus, TaskPhase, ErrorMetrics, ErrorRecord,
)


class TestTaskStateTransitions:
    """状态转换测试"""

    def test_initial_state(self):
        state = TaskState("t1", "test.pdf")
        assert state.status == TaskStatus.PENDING
        assert state.phase == TaskPhase.INIT

    def test_pending_to_processing(self):
        state = TaskState("t1", "test.pdf")
        state.transition(TaskStatus.PROCESSING)
        assert state.status == TaskStatus.PROCESSING
        assert state.started_at is not None

    def test_processing_to_completed(self):
        state = TaskState("t1", "test.pdf")
        state.transition(TaskStatus.PROCESSING)
        state.transition(TaskStatus.COMPLETED)
        assert state.status == TaskStatus.COMPLETED
        assert state.completed_at is not None

    def test_processing_to_partial(self):
        state = TaskState("t1", "test.pdf")
        state.transition(TaskStatus.PROCESSING)
        state.transition(TaskStatus.PARTIAL)
        assert state.status == TaskStatus.PARTIAL

    def test_processing_to_failed(self):
        state = TaskState("t1", "test.pdf")
        state.transition(TaskStatus.PROCESSING)
        state.transition(TaskStatus.FAILED)
        assert state.status == TaskStatus.FAILED

    def test_invalid_transition_ignored(self):
        state = TaskState("t1", "test.pdf")
        state.transition(TaskStatus.COMPLETED)  # invalid: pending → completed
        assert state.status == TaskStatus.PENDING  # unchanged

    def test_completed_is_terminal(self):
        state = TaskState("t1", "test.pdf")
        state.transition(TaskStatus.PROCESSING)
        state.transition(TaskStatus.COMPLETED)
        state.transition(TaskStatus.FAILED)  # invalid
        assert state.status == TaskStatus.COMPLETED


class TestTaskPhases:
    """阶段管理测试"""

    def test_enter_phase(self):
        state = TaskState("t1", "test.pdf")
        state.enter_phase(TaskPhase.PDF_PARSING, "解析中...")
        assert state.phase == TaskPhase.PDF_PARSING
        assert state.phase_message == "解析中..."
        assert state.progress_pct == 10

    def test_phase_progress_tracking(self):
        state = TaskState("t1", "test.pdf")
        state.enter_phase(TaskPhase.PDF_PARSING)
        assert state.progress_pct == 10
        state.enter_phase(TaskPhase.OCR_PROCESSING)
        assert state.progress_pct == 30
        state.enter_phase(TaskPhase.LLM_ANALYSIS)
        assert state.progress_pct == 70
        state.enter_phase(TaskPhase.DONE)
        assert state.progress_pct == 100

    def test_phase_timing(self):
        state = TaskState("t1", "test.pdf")
        state.enter_phase(TaskPhase.PDF_PARSING)
        time.sleep(0.05)
        state.enter_phase(TaskPhase.TEXT_SPLITTING)
        assert "pdf_parsing" in state.phase_timings
        assert state.phase_timings["pdf_parsing"] >= 0.04


class TestErrorMetrics:
    """错误指标测试"""

    def test_record_error(self):
        metrics = ErrorMetrics()
        metrics.record("ocr", "OCRError", "识别失败")
        assert metrics.total_errors == 1
        assert metrics.errors_by_phase["ocr"] == 1
        assert metrics.errors_by_type["OCRError"] == 1

    def test_recovered_error(self):
        metrics = ErrorMetrics()
        metrics.record("ocr", "OCRError", "识别失败", recovered=True)
        assert metrics.recovered_errors == 1
        assert metrics.total_errors == 1

    def test_multiple_errors(self):
        metrics = ErrorMetrics()
        metrics.record("ocr", "OCRError", "err1")
        metrics.record("ocr", "OCRError", "err2")
        metrics.record("llm", "APIError", "err3", recovered=True)
        assert metrics.total_errors == 3
        assert metrics.recovered_errors == 1
        assert metrics.errors_by_phase["ocr"] == 2
        assert metrics.errors_by_phase["llm"] == 1

    def test_to_dict(self):
        metrics = ErrorMetrics()
        metrics.record("ocr", "OCRError", "err1", recovered=True)
        d = metrics.to_dict()
        assert d["total_errors"] == 1
        assert d["recovered_errors"] == 1
        assert d["unrecovered_errors"] == 0
        assert len(d["recent_errors"]) == 1


class TestTaskStateErrorHandling:
    """任务级错误与降级测试"""

    def test_record_error_on_task(self):
        state = TaskState("t1", "test.pdf")
        state.record_error("ocr", "OCRError", "失败", recovered=True)
        assert state.error_metrics.total_errors == 1

    def test_record_degradation(self):
        state = TaskState("t1", "test.pdf")
        state.record_degradation("ocr", "skip_all_ocr", "引擎不可用", "跳过OCR")
        assert len(state.degradations) == 1
        assert state.degradations[0].strategy == "skip_all_ocr"


class TestTaskStateOutput:
    """状态输出测试"""

    def test_user_status_pending(self):
        state = TaskState("t1", "test.pdf")
        status = state.to_user_status()
        assert status["status"] == "pending"
        assert status["task_id"] == "t1"
        assert status["file_name"] == "test.pdf"

    def test_user_status_completed(self):
        state = TaskState("t1", "test.pdf")
        state.transition(TaskStatus.PROCESSING)
        state.summary_count = 3
        state.requirement_count = 5
        state.transition(TaskStatus.COMPLETED)
        status = state.to_user_status()
        assert status["status"] == "completed"
        assert status["summary_count"] == 3

    def test_user_status_partial(self):
        state = TaskState("t1", "test.pdf")
        state.transition(TaskStatus.PROCESSING)
        state.record_degradation("ocr", "skip", "不可用", "跳过")
        state.transition(TaskStatus.PARTIAL)
        status = state.to_user_status()
        assert status["status"] == "partial"
        assert "degradations" in status

    def test_user_status_failed(self):
        state = TaskState("t1", "test.pdf")
        state.transition(TaskStatus.PROCESSING)
        state.final_error = "PDF 损坏"
        state.transition(TaskStatus.FAILED)
        status = state.to_user_status()
        assert status["status"] == "failed"
        assert status["error"] == "PDF 损坏"

    def test_detail_dict(self):
        state = TaskState("t1", "test.pdf")
        state.transition(TaskStatus.PROCESSING)
        state.enter_phase(TaskPhase.PDF_PARSING)
        state.ocr_success_pages = 5
        state.ocr_failed_pages = 2
        detail = state.to_detail_dict()
        assert "phase_timings" in detail
        assert detail["ocr_success_pages"] == 5
        assert detail["ocr_failed_pages"] == 2
        assert "error_metrics" in detail
