import os
from io import BytesIO
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///./test_offerlens.db"
os.environ["JWT_SECRET"] = "test-secret"

from docx import Document
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app


Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)


def auth_client():
    client = TestClient(app)
    response = client.post(
        "/api/auth/register",
        json={"name": "测试用户", "email": "test@example.com", "password": "password123"},
    )
    if response.status_code == 409:
        response = client.post("/api/auth/login", json={"email": "test@example.com", "password": "password123"})
    assert response.status_code == 200
    client.headers.update({"Authorization": f"Bearer {response.json()['access_token']}"})
    return client


def test_resume_analysis_and_export():
    client = auth_client()
    document = Document()
    document.add_paragraph("张三")
    document.add_paragraph("专业技能")
    document.add_paragraph("Python, FastAPI, PostgreSQL, Git")
    document.add_paragraph("项目经历")
    document.add_paragraph("使用 FastAPI 完成职位管理接口，接口响应时间降低 30%。")
    output = BytesIO()
    document.save(output)
    upload = client.post(
        "/api/resumes",
        files={"file": ("resume.docx", output.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert upload.status_code == 200
    resume = upload.json()
    analysis = client.post(
        "/api/analyses",
        json={
            "resume_id": resume["id"],
            "job_title": "Python 后端实习生",
            "company": "OfferLens",
            "jd_text": "负责 Python 后端开发，使用 FastAPI、PostgreSQL 和 Redis，参与接口设计与性能优化。",
        },
    )
    assert analysis.status_code == 200
    assert 0 <= analysis.json()["score"] <= 100
    analysis_id = analysis.json()["id"]
    assert client.get(f"/api/analyses/{analysis_id}/export.docx").status_code == 200
    assert client.get(f"/api/analyses/{analysis_id}/export.pdf").status_code == 200


def teardown_module():
    engine.dispose()
    Path("test_offerlens.db").unlink(missing_ok=True)
