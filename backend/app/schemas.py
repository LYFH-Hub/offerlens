from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    model_config = ConfigDict(from_attributes=True)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ResumeOut(BaseModel):
    id: int
    filename: str
    content_type: str
    parsed_data: dict
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class AnalysisCreate(BaseModel):
    resume_id: int
    job_title: str = Field(min_length=2, max_length=180)
    company: str = Field(default="", max_length=180)
    jd_text: str = Field(min_length=30, max_length=30000)


class AnalysisOut(BaseModel):
    id: int
    resume_id: int
    job_title: str
    company: str
    status: str
    score: int
    evaluation: dict
    optimization: dict
    accepted_change_ids: list
    model_used: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ConfirmChangesRequest(BaseModel):
    accepted_change_ids: list[str] = Field(default_factory=list)

