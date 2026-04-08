"""任务状态机 - 统一的任务生命周期管理与可观测性

提供：
- 任务状态机（pending → processing → completed/failed，含子状态）
- 错误统计指标收集
- 用户可见的详细进度与状态管理
- 业务级降级策略记录
"""
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional

from utils.logger import get_logger

logger = get_logger("task_state")


class TaskStatus(str, Enum):
    """任务主状态"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"  # 部分成功（降级完成）


class TaskPhase(str, Enum):
    """任务处理子阶段"""
    INIT = "init"
    PDF_PARSING = "pdf_parsing"
    OCR_PROCESSING = "ocr_processing"
    TEXT_SPLITTING = "text_splitting"
    LLM_ANALYSIS = "llm_analysis"
    REPORT_GENERATION = "report_generation"
    DONE = "done"


@dataclass
class ErrorRecord:
    """单条错误记录"""
    phase: str
    error_type: str
    message: str
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    recovered: bool = False
    detail: str = ""


@dataclass
class ErrorMetrics:
    """错误统计指标"""
    total_errors: int = 0
    recovered_errors: int = 0
    errors_by_phase: dict = field(default_factory=dict)
    errors_by_type: dict = field(default_factory=dict)
    error_log: list[ErrorRecord] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def record(self, phase: str, error_type: str, message: str,
               recovered: bool = False, detail: str = "") -> None:
        with self._lock:
            self.total_errors += 1
            if recovered:
                self.recovered_errors += 1
            self.errors_by_phase[phase] = self.errors_by_phase.get(phase, 0) + 1
            self.errors_by_type[error_type] = self.errors_by_type.get(error_type, 0) + 1
            self.error_log.append(ErrorRecord(
                phase=phase, error_type=error_type, message=message,
                recovered=recovered, detail=detail,
            ))

    def to_dict(self) -> dict:
        with self._lock:
            return {
                "total_errors": self.total_errors,
                "recovered_errors": self.recovered_errors,
                "unrecovered_errors": self.total_errors - self.recovered_errors,
                "errors_by_phase": dict(self.errors_by_phase),
                "errors_by_type": dict(self.errors_by_type),
                "recent_errors": [
                    {"phase": e.phase, "type": e.error_type, "message": e.message,
                     "recovered": e.recovered, "timestamp": e.timestamp}
                    for e in self.error_log[-10:]
                ],
            }


@dataclass
class DegradationRecord:
    """降级策略记录"""
    phase: str
    strategy: str
    reason: str
    impact: str
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


class TaskState:
    """任务状态机

    管理任务从创建到完成的完整生命周期，提供：
    - 状态转换与校验
    - 子阶段进度追踪
    - 错误指标收集
    - 降级策略记录
    - 用户可见的状态快照
    """

    # 合法的状态转换
    _TRANSITIONS = {
        TaskStatus.PENDING: {TaskStatus.PROCESSING, TaskStatus.FAILED},
        TaskStatus.PROCESSING: {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.PARTIAL},
        TaskStatus.COMPLETED: set(),
        TaskStatus.FAILED: set(),
        TaskStatus.PARTIAL: set(),
    }

    def __init__(self, task_id: str, file_name: str):
        self.task_id = task_id
        self.file_name = file_name
        self.status = TaskStatus.PENDING
        self.phase = TaskPhase.INIT
        self.created_at = datetime.now().isoformat()
        self.started_at: Optional[str] = None
        self.completed_at: Optional[str] = None
        self.elapsed_seconds: float = 0

        # 进度
        self.total_pages: int = 0
        self.file_size_mb: float = 0
        self.progress_pct: float = 0  # 0-100
        self.phase_message: str = "等待处理"

        # 各阶段耗时
        self.phase_timings: dict[str, float] = {}
        self._phase_start: float = 0

        # 错误与降级
        self.error_metrics = ErrorMetrics()
        self.degradations: list[DegradationRecord] = []
        self.final_error: str = ""

        # 结果统计
        self.summary_count: int = 0
        self.requirement_count: int = 0
        self.criteria_count: int = 0
        self.ocr_success_pages: int = 0
        self.ocr_failed_pages: int = 0

        self._lock = threading.Lock()

    def transition(self, new_status: TaskStatus) -> None:
        """执行状态转换"""
        with self._lock:
            allowed = self._TRANSITIONS.get(self.status, set())
            if new_status not in allowed:
                logger.warning(
                    f"任务 {self.task_id}: 非法状态转换 {self.status} -> {new_status}"
                )
                return
            old = self.status
            self.status = new_status
            if new_status == TaskStatus.PROCESSING:
                self.started_at = datetime.now().isoformat()
            elif new_status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.PARTIAL):
                self.completed_at = datetime.now().isoformat()
                if self.started_at:
                    self.elapsed_seconds = round(
                        time.time() - datetime.fromisoformat(self.started_at).timestamp(), 1
                    )
            logger.info(f"任务 {self.task_id}: {old} -> {new_status}")

    def enter_phase(self, phase: TaskPhase, message: str = "") -> None:
        """进入新的处理阶段"""
        with self._lock:
            # 记录上一阶段耗时
            if self._phase_start > 0:
                self.phase_timings[self.phase.value] = round(
                    time.time() - self._phase_start, 2
                )
            self.phase = phase
            self._phase_start = time.time()
            self.phase_message = message or f"正在执行: {phase.value}"
            # 根据阶段估算进度
            phase_progress = {
                TaskPhase.INIT: 0,
                TaskPhase.PDF_PARSING: 10,
                TaskPhase.OCR_PROCESSING: 30,
                TaskPhase.TEXT_SPLITTING: 50,
                TaskPhase.LLM_ANALYSIS: 70,
                TaskPhase.REPORT_GENERATION: 90,
                TaskPhase.DONE: 100,
            }
            self.progress_pct = phase_progress.get(phase, self.progress_pct)
            logger.info(f"任务 {self.task_id}: 进入阶段 {phase.value} ({self.progress_pct}%)")

    def record_error(self, phase: str, error_type: str, message: str,
                     recovered: bool = False, detail: str = "") -> None:
        """记录错误"""
        self.error_metrics.record(phase, error_type, message, recovered, detail)
        level = "WARNING" if recovered else "ERROR"
        logger.log(level, f"任务 {self.task_id} [{phase}] {error_type}: {message}")

    def record_degradation(self, phase: str, strategy: str,
                           reason: str, impact: str) -> None:
        """记录降级策略"""
        self.degradations.append(DegradationRecord(
            phase=phase, strategy=strategy, reason=reason, impact=impact,
        ))
        logger.warning(
            f"任务 {self.task_id}: 降级 [{phase}] {strategy} - {reason}"
        )

    def to_user_status(self) -> dict:
        """生成用户可见的状态快照"""
        with self._lock:
            result = {
                "task_id": self.task_id,
                "status": self.status.value,
                "phase": self.phase.value,
                "progress_pct": self.progress_pct,
                "phase_message": self.phase_message,
                "file_name": self.file_name,
                "total_pages": self.total_pages,
                "file_size_mb": self.file_size_mb,
                "created_at": self.created_at,
                "elapsed_seconds": self.elapsed_seconds,
            }
            if self.status == TaskStatus.COMPLETED:
                result.update({
                    "summary_count": self.summary_count,
                    "requirement_count": self.requirement_count,
                    "criteria_count": self.criteria_count,
                })
            elif self.status == TaskStatus.PARTIAL:
                result.update({
                    "summary_count": self.summary_count,
                    "requirement_count": self.requirement_count,
                    "criteria_count": self.criteria_count,
                    "degradations": [
                        {"phase": d.phase, "strategy": d.strategy,
                         "reason": d.reason, "impact": d.impact}
                        for d in self.degradations
                    ],
                    "error_summary": self.error_metrics.to_dict(),
                })
            elif self.status == TaskStatus.FAILED:
                result["error"] = self.final_error
                result["error_summary"] = self.error_metrics.to_dict()
            return result

    def to_detail_dict(self) -> dict:
        """生成详细状态（含阶段耗时和完整错误日志）"""
        base = self.to_user_status()
        base["phase_timings"] = dict(self.phase_timings)
        base["ocr_success_pages"] = self.ocr_success_pages
        base["ocr_failed_pages"] = self.ocr_failed_pages
        base["error_metrics"] = self.error_metrics.to_dict()
        base["degradations"] = [
            {"phase": d.phase, "strategy": d.strategy,
             "reason": d.reason, "impact": d.impact, "timestamp": d.timestamp}
            for d in self.degradations
        ]
        return base
