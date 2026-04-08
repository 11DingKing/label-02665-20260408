"""日志模块测试"""
import pytest
from pathlib import Path
from utils.logger import setup_logger, get_logger


class TestLogger:
    def test_setup_creates_log_dir(self, tmp_path):
        log_dir = tmp_path / "test_logs"
        setup_logger(log_dir, "DEBUG")
        assert log_dir.exists()

    def test_get_logger_returns_bound(self):
        log = get_logger("test_module")
        # loguru bind 返回的对象应可调用 info/error 等
        assert callable(getattr(log, "info", None))
        assert callable(getattr(log, "error", None))
        assert callable(getattr(log, "warning", None))
        assert callable(getattr(log, "debug", None))

    def test_logger_writes_to_file(self, tmp_path):
        log_dir = tmp_path / "logs"
        setup_logger(log_dir, "INFO")
        log = get_logger("test")
        log.info("测试日志消息")
        # 检查日志文件是否被创建
        log_files = list(log_dir.glob("app_*.log"))
        assert len(log_files) >= 1

    def test_different_log_levels(self, tmp_path):
        """不同日志级别不应抛异常"""
        for level in ["DEBUG", "INFO", "WARNING", "ERROR"]:
            log_dir = tmp_path / f"logs_{level}"
            setup_logger(log_dir, level)
            log = get_logger("test")
            log.info(f"Testing {level}")
