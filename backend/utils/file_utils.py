"""文件操作工具函数"""
import os
from pathlib import Path
from typing import Union


def ensure_dir(path: Union[str, Path]) -> Path:
    """确保目录存在，不存在则创建

    Args:
        path: 目录路径

    Returns:
        Path 对象
    """
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_file_size_mb(file_path: Union[str, Path]) -> float:
    """获取文件大小（MB）

    Args:
        file_path: 文件路径

    Returns:
        文件大小，单位 MB
    """
    return os.path.getsize(file_path) / (1024 * 1024)


def is_pdf_file(file_path: Union[str, Path]) -> bool:
    """检查文件是否为 PDF 格式

    Args:
        file_path: 文件路径

    Returns:
        是否为 PDF 文件
    """
    p = Path(file_path)
    if not p.exists():
        return False
    if p.suffix.lower() != ".pdf":
        return False
    # 检查 PDF 魔数
    with open(p, "rb") as f:
        header = f.read(5)
    return header == b"%PDF-"


def list_pdf_files(directory: Union[str, Path]) -> list[Path]:
    """列出目录下所有 PDF 文件

    Args:
        directory: 目录路径

    Returns:
        PDF 文件路径列表
    """
    d = Path(directory)
    if not d.is_dir():
        return []
    return sorted(d.glob("*.pdf"))
