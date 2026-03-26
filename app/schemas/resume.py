from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class UploadResumeResponse(BaseModel):
    resume_id: UUID
    filename: str
    message: str


class AnalyzeResumeRequest(BaseModel):
    resume_id: UUID


class ResumeAnalysisResponse(BaseModel):
    score: int | None
    strengths: list[str]
    weaknesses: list[str]
    suggestions: list[str]
    missing_skills: list[str] = Field(default_factory=list)
    summary: str = ""


class ResumeDetailResponse(BaseModel):
    resume_id: UUID
    filename: str
    content_type: str
    file_path: str
    upload_time: datetime
    cleaned_text_preview: str = Field(description="First 500 characters of cleaned resume text")
    latest_analysis: ResumeAnalysisResponse | None
