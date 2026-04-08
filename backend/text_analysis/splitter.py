"""文本分割器 - 基于 LangChain 实现智能文本分割"""
from dataclasses import dataclass
from typing import Optional

from langchain_text_splitters import RecursiveCharacterTextSplitter

from configs.settings import get_settings
from utils.logger import get_logger
from utils.text_utils import count_tokens

logger = get_logger("text_analysis")


@dataclass
class TextChunk:
    """文本块"""
    index: int
    content: str
    token_count: int
    start_char: int = 0
    end_char: int = 0
    metadata: dict = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class TextSplitter:
    """智能文本分割器

    针对中文招标文档优化：
    - 按章节标题优先分割
    - 保持语义完整性
    - 支持自定义 chunk 大小和重叠
    """

    # 中文文档常见分隔符（按优先级排序）
    CHINESE_SEPARATORS = [
        "\n第",       # 章节标题
        "\n一、",     # 一级标题
        "\n二、",
        "\n三、",
        "\n（一）",   # 二级标题
        "\n（二）",
        "\n1.",       # 数字编号
        "\n2.",
        "\n\n",       # 段落
        "\n",         # 换行
        "。",         # 句号
        "；",         # 分号
        "，",         # 逗号
        " ",          # 空格
    ]

    def __init__(self, chunk_size: int = 0, chunk_overlap: int = 0):
        self.settings = get_settings()
        self.chunk_size = chunk_size or self.settings.chunk_size
        self.chunk_overlap = chunk_overlap or self.settings.chunk_overlap

        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=self.CHINESE_SEPARATORS,
            length_function=len,
            is_separator_regex=False,
        )

    def split(self, text: str, metadata: Optional[dict] = None) -> list[TextChunk]:
        """分割文本为多个块

        Args:
            text: 待分割文本
            metadata: 附加元数据

        Returns:
            TextChunk 列表
        """
        if not text.strip():
            logger.warning("输入文本为空，跳过分割")
            return []

        raw_chunks = self._splitter.split_text(text)
        chunks = []
        current_pos = 0

        for idx, content in enumerate(raw_chunks):
            start = text.find(content, current_pos)
            if start == -1:
                start = current_pos
            end = start + len(content)

            chunk = TextChunk(
                index=idx,
                content=content,
                token_count=count_tokens(content),
                start_char=start,
                end_char=end,
                metadata=metadata.copy() if metadata else {},
            )
            chunks.append(chunk)
            current_pos = max(current_pos, start + 1)

        logger.info(
            f"文本分割完成: {len(text)} 字符 -> {len(chunks)} 个块, "
            f"平均 {sum(c.token_count for c in chunks) // max(len(chunks), 1)} tokens/块"
        )
        return chunks
