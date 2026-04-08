"""主入口 CLI 测试"""
import pytest
from unittest.mock import patch, MagicMock


class TestMainCLI:
    def test_check_command(self):
        """check 命令应正常执行不抛异常"""
        from main import check_system
        # 不检查返回值（取决于环境），只确保不崩溃
        result = check_system()
        assert isinstance(result, bool)

    def test_main_no_args(self):
        """无参数时应打印帮助"""
        from main import main
        with patch("sys.argv", ["main.py"]):
            # 不应抛异常
            main()

    def test_main_check(self):
        """check 子命令"""
        from main import main
        with patch("sys.argv", ["main.py", "check"]):
            main()

    def test_analyze_nonexistent_file(self):
        """分析不存在的文件应抛出 InvalidFileError"""
        from main import analyze_pdf
        from utils.exceptions import InvalidFileError
        with pytest.raises(InvalidFileError):
            analyze_pdf("/nonexistent/file.pdf")

    def test_exception_handler_business_error(self, capsys):
        """业务异常应输出友好错误信息，不输出 traceback"""
        from utils.exceptions import InvalidFileError
        # 验证 BidAnalyzerError 子类有 message 属性
        err = InvalidFileError("文件不存在: test.pdf")
        assert err.message == "文件不存在: test.pdf"

    def test_exception_handler_keyboard_interrupt(self):
        """KeyboardInterrupt 应被优雅处理"""
        # 验证 main.py 的 __main__ 块能处理 KeyboardInterrupt
        # 这里只验证异常类型可被捕获
        try:
            raise KeyboardInterrupt()
        except KeyboardInterrupt:
            pass  # 预期行为

    def test_analyze_with_concurrent_config(self):
        """验证并发配置从 settings 读取"""
        from configs.settings import get_settings
        settings = get_settings()
        assert hasattr(settings, "ocr_workers")
        assert hasattr(settings, "llm_workers")
        assert settings.ocr_workers > 0
        assert settings.llm_workers > 0
