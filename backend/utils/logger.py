"""日志管理模块 - 基于 loguru 实现结构化日志"""
import sys
from pathlib import Path

from loguru import logger


def setup_logger(log_dir: Path, log_level: str = "INFO") -> None:
    """初始化日志配置

    Args:
        log_dir: 日志文件目录
        log_level: 日志级别
    """
    logger.remove()

    # 控制台输出 - 彩色格式
    logger.add(
        sys.stderr,
        level=log_level,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{module}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        ),
        colorize=True,
    )

    # 文件输出 - 按天轮转
    log_dir.mkdir(parents=True, exist_ok=True)
    logger.add(
        log_dir / "app_{time:YYYY-MM-DD}.log",
        level=log_level,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {module}:{function}:{line} | {message}",
        rotation="00:00",
        retention="30 days",
        compression="gz",
        encoding="utf-8",
    )

    logger.info(f"日志系统初始化完成，级别: {log_level}，目录: {log_dir}")


def get_logger(name: str = "bid_analyzer"):
    """获取带模块名的 logger 实例"""
    return logger.bind(module=name)
