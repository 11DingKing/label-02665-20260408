"""文件工具函数测试 - 全面覆盖"""
from pathlib import Path

import pytest
from utils.file_utils import ensure_dir, is_pdf_file, get_file_size_mb, list_pdf_files


class TestEnsureDir:
    def test_create_new_dir(self, tmp_path):
        new_dir = tmp_path / "test_dir" / "sub_dir"
        result = ensure_dir(new_dir)
        assert result.exists()
        assert result.is_dir()

    def test_existing_dir(self, tmp_path):
        result = ensure_dir(tmp_path)
        assert result.exists()

    def test_returns_path_object(self, tmp_path):
        result = ensure_dir(str(tmp_path / "new"))
        assert isinstance(result, Path)

    def test_nested_creation(self, tmp_path):
        deep = tmp_path / "a" / "b" / "c" / "d"
        result = ensure_dir(deep)
        assert result.exists()


class TestIsPdfFile:
    def test_valid_pdf(self, tmp_path):
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b"%PDF-1.4 fake content")
        assert is_pdf_file(pdf_file) is True

    def test_non_pdf_extension(self, tmp_path):
        txt_file = tmp_path / "test.txt"
        txt_file.write_text("not a pdf")
        assert is_pdf_file(txt_file) is False

    def test_nonexistent_file(self):
        assert is_pdf_file("/nonexistent/file.pdf") is False

    def test_wrong_magic_bytes(self, tmp_path):
        fake_pdf = tmp_path / "fake.pdf"
        fake_pdf.write_bytes(b"not a pdf file")
        assert is_pdf_file(fake_pdf) is False

    def test_string_path(self, tmp_path):
        pdf_file = tmp_path / "test.pdf"
        pdf_file.write_bytes(b"%PDF-1.7 content")
        assert is_pdf_file(str(pdf_file)) is True

    def test_empty_file_with_pdf_ext(self, tmp_path):
        empty = tmp_path / "empty.pdf"
        empty.write_bytes(b"")
        assert is_pdf_file(empty) is False


class TestGetFileSizeMb:
    def test_file_size_1mb(self, tmp_path):
        test_file = tmp_path / "test.bin"
        test_file.write_bytes(b"x" * 1024 * 1024)
        size = get_file_size_mb(test_file)
        assert abs(size - 1.0) < 0.01

    def test_small_file(self, tmp_path):
        test_file = tmp_path / "small.txt"
        test_file.write_text("hello")
        size = get_file_size_mb(test_file)
        assert size < 0.001

    def test_empty_file(self, tmp_path):
        test_file = tmp_path / "empty.bin"
        test_file.write_bytes(b"")
        assert get_file_size_mb(test_file) == 0.0


class TestListPdfFiles:
    def test_list_pdfs(self, tmp_path):
        (tmp_path / "a.pdf").write_bytes(b"%PDF-content")
        (tmp_path / "b.pdf").write_bytes(b"%PDF-content")
        (tmp_path / "c.txt").write_text("not pdf")
        result = list_pdf_files(tmp_path)
        assert len(result) == 2
        assert all(p.suffix == ".pdf" for p in result)

    def test_empty_dir(self, tmp_path):
        assert list_pdf_files(tmp_path) == []

    def test_nonexistent_dir(self):
        assert list_pdf_files("/nonexistent/dir") == []

    def test_sorted_order(self, tmp_path):
        (tmp_path / "z.pdf").write_bytes(b"data")
        (tmp_path / "a.pdf").write_bytes(b"data")
        result = list_pdf_files(tmp_path)
        assert result[0].name == "a.pdf"
        assert result[1].name == "z.pdf"
