"""配置模块测试"""
import os
import pytest
from pathlib import Path


class TestSettings:
    def test_default_values(self):
        from configs.settings import Settings
        s = Settings(deepseek_api_key="test_key")
        assert s.app_name == "标书分析系统"
        assert s.app_version == "1.0.0"
        assert s.debug is False
        assert s.chunk_size == 2000
        assert s.chunk_overlap == 200
        assert s.pdf_max_pages == 1000
        assert s.ocr_lang == "ch"

    def test_performance_defaults(self):
        """性能优化配置默认值"""
        from configs.settings import Settings
        s = Settings(deepseek_api_key="test_key")
        assert s.ocr_workers == 4
        assert s.llm_workers == 3
        assert s.pdf_batch_size == 50

    def test_config_py_compatibility(self):
        """config.py 兼容入口应正常导入"""
        from configs.config import get_settings, Settings
        s = get_settings()
        assert isinstance(s, Settings)
        assert s.app_name == "标书分析系统"

    def test_api_key_warning(self):
        """未设置 API Key 时应发出警告"""
        from configs.settings import Settings
        with pytest.warns(UserWarning, match="DEEPSEEK_API_KEY"):
            Settings(deepseek_api_key="")

    def test_ensure_dirs(self, tmp_path):
        from configs.settings import Settings
        s = Settings(
            deepseek_api_key="test",
            log_dir=tmp_path / "logs",
            output_dir=tmp_path / "output",
        )
        s.ensure_dirs()
        assert (tmp_path / "logs").exists()
        assert (tmp_path / "output").exists()

    def test_get_settings_singleton(self):
        from configs.settings import get_settings
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2

    def test_custom_env_override(self, monkeypatch):
        """环境变量应覆盖默认值"""
        from configs.settings import Settings
        monkeypatch.setenv("CHUNK_SIZE", "500")
        monkeypatch.setenv("DEEPSEEK_API_KEY", "env_key_123")
        s = Settings()
        assert s.chunk_size == 500
        assert s.deepseek_api_key == "env_key_123"
