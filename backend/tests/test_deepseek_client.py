"""DeepSeek API client tests - using mocks"""
import pytest
from unittest.mock import MagicMock, patch

from api_integration.deepseek_client import DeepSeekClient
from utils.exceptions import APIConnectionError, APIRateLimitError


def _make_mock_response(content="result", prompt_tokens=10, completion_tokens=5):
    """Helper to create a mock API response"""
    resp = MagicMock()
    resp.choices = [MagicMock()]
    resp.choices[0].message.content = content
    resp.usage.prompt_tokens = prompt_tokens
    resp.usage.completion_tokens = completion_tokens
    return resp


class TestDeepSeekClient:
    def test_init_without_api_key(self, monkeypatch):
        monkeypatch.setenv("DEEPSEEK_API_KEY", "")
        client = DeepSeekClient(api_key="")
        assert client._client is None

    def test_init_with_api_key(self):
        client = DeepSeekClient(api_key="test_key_123")
        assert client._client is not None

    def test_health_check_no_client(self, monkeypatch):
        monkeypatch.setenv("DEEPSEEK_API_KEY", "")
        client = DeepSeekClient(api_key="")
        assert client.health_check() is False

    def test_chat_no_client_raises(self, monkeypatch):
        monkeypatch.setenv("DEEPSEEK_API_KEY", "")
        client = DeepSeekClient(api_key="")
        with pytest.raises(APIRateLimitError):
            client.chat("test prompt")

    def test_chat_success(self):
        client = DeepSeekClient(api_key="test_key")
        client._client = MagicMock()
        client._sdk_type = "openai"
        client._client.chat.completions.create.return_value = _make_mock_response("OK")
        result = client.chat("test")
        assert result == "OK"

    def test_chat_rate_limit(self):
        """429 should raise APIRateLimitError immediately (no retry)"""
        client = DeepSeekClient(api_key="test_key")
        client._client = MagicMock()
        client._sdk_type = "openai"
        client._client.chat.completions.create.side_effect = Exception(
            "Error code: 429 rate_limit_exceeded"
        )
        with pytest.raises(APIRateLimitError):
            client.chat("test")

    def test_chat_generic_error(self):
        """Network errors raise APIConnectionError after retries"""
        client = DeepSeekClient(api_key="test_key")
        client._client = MagicMock()
        client._sdk_type = "openai"
        client._client.chat.completions.create.side_effect = Exception("Network error")
        with pytest.raises(APIConnectionError):
            client.chat("test")

    def test_chat_custom_params(self):
        client = DeepSeekClient(api_key="test_key")
        client._client = MagicMock()
        client._sdk_type = "openai"
        client._client.chat.completions.create.return_value = _make_mock_response("r")
        result = client.chat("test", temperature=0.5, max_tokens=100)
        assert result == "r"
        call_kwargs = client._client.chat.completions.create.call_args[1]
        assert call_kwargs["temperature"] == 0.5
        assert call_kwargs["max_tokens"] == 100

    def test_chat_custom_system_prompt(self):
        client = DeepSeekClient(api_key="test_key")
        client._client = MagicMock()
        client._sdk_type = "openai"
        client._client.chat.completions.create.return_value = _make_mock_response("r")
        client.chat("test", system_prompt="custom system")
        call_kwargs = client._client.chat.completions.create.call_args[1]
        assert call_kwargs["messages"][0]["content"] == "custom system"

    def test_batch_analyze_success(self):
        client = DeepSeekClient(api_key="test_key")
        client._client = MagicMock()
        client._sdk_type = "openai"
        client._client.chat.completions.create.return_value = _make_mock_response("ok")
        results = client.batch_analyze(["p1", "p2", "p3"])
        assert len(results) == 3
        assert all(r == "ok" for r in results)

    def test_batch_analyze_partial_failure(self):
        """Second call fails, should return empty string for it"""
        client = DeepSeekClient(api_key="test_key")
        client._client = MagicMock()
        client._sdk_type = "openai"
        ok_resp = _make_mock_response("ok")
        # First call OK, second raises rate limit (no retry), third OK
        client._client.chat.completions.create.side_effect = [
            ok_resp,
            Exception("Error code: 429 rate_limit_exceeded"),
            ok_resp,
        ]
        results = client.batch_analyze(["p1", "p2", "p3"])
        assert len(results) == 3
        assert results[0] == "ok"
        assert results[1] == ""
        assert results[2] == "ok"

    def test_health_check_success(self):
        client = DeepSeekClient(api_key="test_key")
        client._client = MagicMock()
        client._sdk_type = "openai"
        client._client.chat.completions.create.return_value = _make_mock_response("pong")
        assert client.health_check() is True

    def test_health_check_failure(self):
        client = DeepSeekClient(api_key="test_key")
        client._client = MagicMock()
        client._sdk_type = "openai"
        client._client.chat.completions.create.side_effect = Exception("fail")
        assert client.health_check() is False

    def test_sdk_type_set_on_init(self):
        """初始化时应设置 SDK 类型"""
        client = DeepSeekClient(api_key="test_key")
        assert client._sdk_type in ("openai", "deepseek")

    def test_sdk_fallback_to_openai(self):
        """deepseek 包未安装时应回退到 openai"""
        with patch.dict("sys.modules", {"deepseek": None}):
            client = DeepSeekClient(api_key="test_key")
            # 应该成功初始化（使用 openai）
            assert client._client is not None
