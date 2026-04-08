"""基础配置文件 - Prompt 要求的 config.py 入口

本文件作为配置模块的兼容入口，实际配置逻辑由 settings.py 实现。
支持两种导入方式：
    from configs.config import get_settings, Settings
    from configs.settings import get_settings, Settings
"""
from configs.settings import Settings, get_settings

__all__ = ["Settings", "get_settings"]
