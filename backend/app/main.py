from contextlib import asynccontextmanager
from io import BytesIO
from urllib.parse import quote

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .database import Base, engine, get_db
from .deps import current_user
from .models import Analysis, Resume, User
from .schemas import (
    AnalysisCreate,
    AnalysisOut,
    AuthResponse,
    ConfirmChangesRequest,
    LoginRequest,
    RegisterRequest,
    ResumeOut,
    UserOut,
)
from .security import create_access_token, hash_password, verify_password
from .services.exporter import build_export_sections, create_docx, create_pdf
from .services.qianwen import analyze_resume
from .services.resume_parser import parse_uploaded_resume
from .services.rule_engine import evaluate_with_rules


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="OfferLens API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.frontend_origin,
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "ai_configured": bool(settings.qianwen_api_key),
        "model": settings.qianwen_model if settings.qianwen_api_key else "rule-engine",
    }


@app.post("/api/auth/register", response_model=AuthResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="该邮箱已注册")
    user = User(name=payload.name.strip(), email=email, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return AuthResponse(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@app.post("/api/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower().strip()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="邮箱或密码错误")
    return AuthResponse(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@app.get("/api/auth/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@app.post("/api/resumes", response_model=ResumeOut)
async def upload_resume(
    file: UploadFile = File(...),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"文件不能超过 {settings.max_upload_mb}MB")
    try:
        raw_text, parsed_data = parse_uploaded_resume(file.filename or "resume", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    resume = Resume(
        owner_id=user.id,
        filename=file.filename or "resume",
        content_type=file.content_type or "",
        raw_text=raw_text,
        parsed_data=parsed_data,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return resume


@app.get("/api/resumes", response_model=list[ResumeOut])
def list_resumes(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(Resume).where(Resume.owner_id == user.id).order_by(Resume.created_at.desc())))


@app.delete("/api/resumes/{resume_id}", status_code=204)
def delete_resume(resume_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    resume = db.scalar(select(Resume).where(Resume.id == resume_id, Resume.owner_id == user.id))
    if resume is None:
        raise HTTPException(status_code=404, detail="简历不存在")
    db.delete(resume)
    db.commit()


@app.post("/api/analyses", response_model=AnalysisOut)
async def create_analysis(
    payload: AnalysisCreate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    resume = db.scalar(select(Resume).where(Resume.id == payload.resume_id, Resume.owner_id == user.id))
    if resume is None:
        raise HTTPException(status_code=404, detail="简历不存在")
    try:
        evaluation, optimization, model_used = await analyze_resume(
            resume.raw_text,
            resume.parsed_data,
            payload.jd_text,
            payload.job_title,
            payload.company,
        )
    except Exception as exc:
        evaluation, optimization = evaluate_with_rules(resume.raw_text, payload.jd_text)
        evaluation["ai_warning"] = f"千问调用失败，已使用规则评分：{str(exc)[:160]}"
        model_used = "rule-engine-fallback"
    analysis = Analysis(
        owner_id=user.id,
        resume_id=resume.id,
        job_title=payload.job_title.strip(),
        company=payload.company.strip(),
        jd_text=payload.jd_text.strip(),
        score=int(evaluation.get("score", 0)),
        evaluation=evaluation,
        optimization=optimization,
        model_used=model_used,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


@app.get("/api/analyses", response_model=list[AnalysisOut])
def list_analyses(user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Analysis).where(Analysis.owner_id == user.id).order_by(Analysis.created_at.desc())
    return list(db.scalars(query))


@app.get("/api/analyses/{analysis_id}", response_model=AnalysisOut)
def get_analysis(analysis_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    analysis = db.scalar(select(Analysis).where(Analysis.id == analysis_id, Analysis.owner_id == user.id))
    if analysis is None:
        raise HTTPException(status_code=404, detail="分析记录不存在")
    return analysis


@app.put("/api/analyses/{analysis_id}/changes", response_model=AnalysisOut)
def confirm_changes(
    analysis_id: int,
    payload: ConfirmChangesRequest,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    analysis = db.scalar(select(Analysis).where(Analysis.id == analysis_id, Analysis.owner_id == user.id))
    if analysis is None:
        raise HTTPException(status_code=404, detail="分析记录不存在")
    valid_ids = {item.get("id") for item in analysis.optimization.get("changes", [])}
    analysis.accepted_change_ids = [item for item in payload.accepted_change_ids if item in valid_ids]
    db.commit()
    db.refresh(analysis)
    return analysis


def _export_analysis(analysis_id: int, kind: str, user: User, db: Session):
    analysis = db.scalar(select(Analysis).where(Analysis.id == analysis_id, Analysis.owner_id == user.id))
    if analysis is None:
        raise HTTPException(status_code=404, detail="分析记录不存在")
    sections = build_export_sections(analysis.resume.parsed_data, analysis.optimization, analysis.accepted_change_ids)
    if kind == "docx":
        content = create_docx(analysis.resume.parsed_data, sections)
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        content = create_pdf(analysis.resume.parsed_data, sections)
        media_type = "application/pdf"
    filename = quote(f"OfferLens-{analysis.job_title}.{kind}")
    return StreamingResponse(
        BytesIO(content),
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


@app.get("/api/analyses/{analysis_id}/export.docx")
def export_docx(analysis_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _export_analysis(analysis_id, "docx", user, db)


@app.get("/api/analyses/{analysis_id}/export.pdf")
def export_pdf(analysis_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _export_analysis(analysis_id, "pdf", user, db)
