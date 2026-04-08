"""DeepSeek API 客户端 - 支持 DeepSeek 官方 SDK 和 OpenAI 兼容接口

优先使用 deepseek 官方 Python SDK（pip install deepseek），
若未安装则自动回退到 OpenAI SDK 兼容模式（DeepSeek API 官方推荐的兼容方案）。
"""
from typing import Optional

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    retry_if_not_exception_type,
)

from configs.prompts import SYSTEM_PROMPT
from configs.settings import get_settings
from utils.exceptions import APIConnectionError, APIRateLimitError
from utils.logger import get_logger

logger = get_logger("api_integration")


def _create_client(api_key: str, base_url: str):
    """创建 API 客户端，优先使用 DeepSeek 官方 SDK，回退到 OpenAI SDK

    Returns:
        (client, sdk_type): 客户端实例和 SDK 类型标识
    """
    # 优先尝试 DeepSeek 官方 SDK
    try:
        from deepseek import DeepSeekAPI
        client = DeepSeekAPI(api_key=api_key)
        logger.info("使用 DeepSeek 官方 SDK 初始化客户端")
        return client, "deepseek"
    except ImportError:
        pass
    except Exception as e:
        logger.warning(f"DeepSeek SDK 初始化失败，回退到 OpenAI 兼容模式: {e}")

    # 回退到 OpenAI SDK（DeepSeek API 官方推荐的兼容方案）
    from openai import OpenAI
    client = OpenAI(api_key=api_key, base_url=base_url)
    logger.info("使用 OpenAI 兼容 SDK 初始化客户端（DeepSeek API 兼容模式）")
    return client, "openai"


class DeepSeekClient:
    """DeepSeek API 客户端

    特性：
    - 优先使用 DeepSeek 官方 Python SDK
    - 自动回退到 OpenAI SDK 兼容模式
    - 自动重试（指数退避），限流错误不重试
    - 详细日志记录
    """

    def __init__(self, api_key: str = "", base_url: str = ""):
        self.settings = get_settings()
        self._api_key = api_key or self.settings.deepseek_api_key
        self._base_url = base_url or self.settings.deepseek_base_url
        self._sdk_type = None

        if not self._api_key:
            logger.warning("DeepSeek API Key 未配置，API 功能不可用")
            self._client = None
        else:
            self._client, self._sdk_type = _create_client(self._api_key, self._base_url)
            logger.info("DeepSeek API 客户端初始化成功")

    def health_check(self) -> bool:
        """检查 API 连接是否正常"""
        if not self._client:
            return False
        try:
            if self._sdk_type == "deepseek":
                # DeepSeek 官方 SDK 使用 chat_completion
                response = self._client.chat_completion(prompt="ping")
                return response is not None
            else:
                response = self._client.chat.completions.create(
                    model=self.settings.deepseek_model,
                    messages=[{"role": "user", "content": "ping"}],
                    max_tokens=10,
                )
                return response.choices[0].message.content is not None
        except Exception as e:
            logger.error(f"API 健康检查失败: {e}")
            return False

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=(
            retry_if_exception_type(APIConnectionError)
            & retry_if_not_exception_type(APIRateLimitError)
        ),
        reraise=True,
        before_sleep=lambda retry_state: logger.warning(
            f"API 请求失败，{retry_state.next_action.sleep} 秒后重试 "
            f"(第 {retry_state.attempt_number} 次)"
        ),
    )
    def chat(
        self,
        prompt: str,
        system_prompt: str = "",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """发送聊天请求

        Args:
            prompt: 用户提示词
            system_prompt: 系统提示词（默认使用配置中的）
            temperature: 温度参数
            max_tokens: 最大 token 数

        Returns:
            模型响应文本

        Raises:
            APIConnectionError: API 连接失败
            APIRateLimitError: API 限流（不会重试）
        """
        if not self._client:
            raise APIRateLimitError("API 客户端未初始化，请检查 DEEPSEEK_API_KEY 配置")

        temp = temperature or self.settings.deepseek_temperature
        tokens = max_tokens or self.settings.deepseek_max_tokens

        try:
            if self._sdk_type == "deepseek":
                result = self._chat_deepseek_sdk(prompt, system_prompt, temp, tokens)
            else:
                result = self._chat_openai_sdk(prompt, system_prompt, temp, tokens)

            logger.info("API 请求成功")
            return result
        except (APIConnectionError, APIRateLimitError):
            raise
        except Exception as e:
            error_msg = str(e)
            if "rate_limit" in error_msg.lower() or "429" in error_msg:
                raise APIRateLimitError(f"API 限流: {error_msg}")
            raise APIConnectionError(f"API 请求失败: {error_msg}")

    def _chat_deepseek_sdk(self, prompt: str, system_prompt: str, temperature: float, max_tokens: int) -> str:
        """通过 DeepSeek 官方 SDK 发送请求"""
        messages = [
            {"role": "system", "content": system_prompt or SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]
        response = self._client.chat_completion(
            prompt=messages,
            model=self.settings.deepseek_model,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return response if isinstance(response, str) else str(response)

    def _chat_openai_sdk(self, prompt: str, system_prompt: str, temperature: float, max_tokens: int) -> str:
        """通过 OpenAI 兼容 SDK 发送请求"""
        messages = [
            {"role": "system", "content": system_prompt or SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]
        response = self._client.chat.completions.create(
            model=self.settings.deepseek_model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        result = response.choices[0].message.content
        logger.info(
            f"输入 tokens: {response.usage.prompt_tokens}, "
            f"输出 tokens: {response.usage.completion_tokens}"
        )
        return result

    def batch_analyze(self, prompts: list[str], system_prompt: str = "") -> list[str]:
        """批量分析

        Args:
            prompts: 提示词列表
            system_prompt: 系统提示词

        Returns:
            响应文本列表
        """
        results = []
        total = len(prompts)
        for idx, prompt in enumerate(prompts, 1):
            try:
                result = self.chat(prompt, system_prompt=system_prompt)
                results.append(result)
            except (APIConnectionError, APIRateLimitError) as e:
                logger.error(f"批量分析 {idx}/{total} 失败: {e.message}")
                results.append("")
            except Exception as e:
                logger.error(f"批量分析 {idx}/{total} 异常: {e}")
                results.append("")
            if idx % 5 == 0:
                logger.info(f"批量分析进度: {idx}/{total}")
        return results
