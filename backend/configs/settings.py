"""系统配置管理 - 基于 pydantic-settings 实现类型安全的配置加载"""
import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """全局配置，优先从环境变量 / .env 文件加载"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── 项目基础 ──
    app_name: str = "标书分析系统"
    app_version: str = "1.0.0"
    debug: bool = False
    base_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parent.parent)

    # ── DeepSeek API ──
    deepseek_api_key: str = Field(default="", description="DeepSeek API Key")
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    deepseek_max_tokens: int = 4096
    deepseek_temperature: float = 0.1

    # ── PDF 解析 ──
    pdf_max_pages: int = 1000
    pdf_dpi: int = 300

    # ── OCR ──
    ocr_lang: str = "ch"
    ocr_use_gpu: bool = False
    ocr_confidence_threshold: float = 0.6

    # ── 文本分割 ──
    chunk_size: int = 2000
    chunk_overlap: int = 200

    # ── 性能优化 ──
    ocr_workers: int = 4          # OCR 并发线程数
    llm_workers: int = 3          # LLM 并发请求数
    pdf_batch_size: int = 50      # PDF 解析批次日志间隔

    # ── 日志 ──
    log_level: str = "INFO"
    log_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parent.parent / "logs")

    # ── 输出 ──
    output_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parent.parent / "output")

    @field_validator("deepseek_api_key")
    @classmethod
    def validate_api_key(cls, v: str) -> str:
        if not v:
            import warnings
            warnings.warn("DEEPSEEK_API_KEY 未设置，API 分析功能将不可用")
        return v

    def ensure_dirs(self) -> None:
        """确保必要目录存在"""
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)


@lru_cache()
def get_settings() -> Settings:
    """获取全局配置单例"""
    settings = Settings()
    settings.ensure_dirs()
    return settings
