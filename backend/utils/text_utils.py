"""文本处理工具函数"""
import re
from typing import Optional


def clean_text(text: str) -> str:
    """清洗文本：去除多余空白、特殊字符

    Args:
        text: 原始文本

    Returns:
        清洗后的文本
    """
    if not text:
        return ""
    # 替换连续空白为单个空格
    text = re.sub(r"[ \t]+", " ", text)
    # 替换连续换行为双换行
    text = re.sub(r"\n{3,}", "\n\n", text)
    # 去除首尾空白
    text = text.strip()
    return text


def count_tokens(text: str, encoding_name: str = "cl100k_base") -> int:
    """估算文本 token 数量

    Args:
        text: 输入文本
        encoding_name: tiktoken 编码名称

    Returns:
        token 数量
    """
    try:
        import tiktoken
        encoding = tiktoken.get_encoding(encoding_name)
        return len(encoding.encode(text))
    except ImportError:
        # 降级：按字符数粗略估算（中文约 1.5 token/字）
        chinese_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
        other_chars = len(text) - chinese_chars
        return int(chinese_chars * 1.5 + other_chars * 0.25)


def truncate_text(text: str, max_length: int = 500, suffix: str = "...") -> str:
    """截断文本到指定长度

    Args:
        text: 输入文本
        max_length: 最大长度
        suffix: 截断后缀

    Returns:
        截断后的文本
    """
    if len(text) <= max_length:
        return text
    return text[: max_length - len(suffix)] + suffix


def extract_chinese_text(text: str) -> str:
    """提取文本中的中文内容

    Args:
        text: 输入文本

    Returns:
        仅包含中文及标点的文本
    """
    pattern = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef\s，。！？；：""''（）【】]+")
    matches = pattern.findall(text)
    return "".join(matches)
