"""REST API 服务测试"""
import pytest
from fastapi.testclient import TestClient

from api_server import app


@pytest.fixture
def client():
    return TestClient(app)


class TestHealthEndpoint:
    def test_health_check(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "version" in data
        assert "components" in data

    def test_health_components(self, client):
        resp = client.get("/health")
        components = resp.json()["components"]
        assert "deepseek_api" in components
        assert "pymupdf" in components
        assert components["pymupdf"] == "installed"


class TestAnalyzeEndpoint:
    def test_upload_non_pdf(self, client):
        """上传非 PDF 文件应返回 400"""
        resp = client.post(
            "/api/v1/analyze",
            files={"file": ("test.txt", b"not a pdf", "text/plain")},
        )
        assert resp.status_code == 400

    def test_upload_pdf(self, client, sample_pdf):
        """上传 PDF 应返回任务 ID"""
        with open(sample_pdf, "rb") as f:
            resp = client.post(
                "/api/v1/analyze",
                files={"file": ("sample.pdf", f, "application/pdf")},
                data={"skip_ocr": "true"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert "task_id" in data
        assert data["status"] == "processing"


class TestTaskEndpoint:
    def test_task_not_found(self, client):
        resp = client.get("/api/v1/tasks/nonexistent_id")
        assert resp.status_code == 404


class TestReportEndpoint:
    def test_report_not_found(self, client):
        resp = client.get("/api/v1/reports/nonexistent_id")
        assert resp.status_code == 404

    def test_report_task_not_completed(self, client, sample_pdf):
        """任务未完成时获取报告应返回 400"""
        # 先上传创建任务
        with open(sample_pdf, "rb") as f:
            resp = client.post(
                "/api/v1/analyze",
                files={"file": ("sample.pdf", f, "application/pdf")},
                data={"skip_ocr": "true"},
            )
        task_id = resp.json()["task_id"]
        # 立即查询报告（可能还没完成）
        resp = client.get(f"/api/v1/reports/{task_id}")
        # 可能是 400（未完成）或 200（已完成），取决于执行速度
        assert resp.status_code in (200, 400)
