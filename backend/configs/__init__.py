"""配置模块 - 管理系统全局配置

支持通过 config.py 或 settings.py 两种路径导入：
    from configs import get_settings
    from configs.config import get_settings
    from configs.settings import get_settings
"""
from configs.settings import Settings, get_settings

__all__ = ["Settings", "get_settings"]
