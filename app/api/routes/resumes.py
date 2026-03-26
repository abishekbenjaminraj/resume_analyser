from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.db.models import Resume, ResumeAnalysis
from app.db.session import get_db
from app.schemas.resume import AnalyzeResumeRequest, ResumeAnalysisResponse, ResumeDetailResponse, UploadResumeResponse
from app.services.analyzer import analyze_resume_with_groq, normalize_analysis
from app.services.parser import extract_text_from_bytes, read_upload_file
from app.services.storage import save_resume_file
from app.services.text import clean_resume_text


router = APIRouter(tags=["resumes"])


@router.post("/upload", response_model=UploadResumeResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db)) -> UploadResumeResponse:
    file_bytes, extension = await read_upload_file(file, settings.max_file_size_mb)
    raw_text = extract_text_from_bytes(file_bytes, extension)
    cleaned_text = clean_resume_text(raw_text)

    if not cleaned_text:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Resume text is empty after cleaning")

    file_path = save_resume_file(file, file_bytes, settings.resume_storage_dir)

    resume = Resume(
        filename=file.filename or "uploaded_resume",
        file_path=file_path,
        content_type=file.content_type or "application/octet-stream",
        content=raw_text,
        cleaned_text=cleaned_text,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)

    return UploadResumeResponse(
        resume_id=resume.id,
        filename=resume.filename,
        message="Resume uploaded and processed successfully",
    )


@router.post("/analyze", response_model=ResumeAnalysisResponse)
async def analyze_resume(payload: AnalyzeResumeRequest, db: Session = Depends(get_db)) -> ResumeAnalysisResponse:
    resume = db.get(Resume, payload.resume_id)
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    feedback = await analyze_resume_with_groq(resume.cleaned_text)
    normalized = normalize_analysis(feedback)
    analysis = ResumeAnalysis(
        resume_id=resume.id,
        score=normalized["score"],
        summary=normalized["summary"],
        strengths=normalized["strengths"],
        weaknesses=normalized["weaknesses"],
        suggestions=normalized["suggestions"],
        missing_skills=normalized["missing_skills"],
        raw_feedback=feedback,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    return ResumeAnalysisResponse(
        score=analysis.score,
        strengths=analysis.strengths,
        weaknesses=analysis.weaknesses,
        suggestions=analysis.suggestions,
        missing_skills=analysis.missing_skills,
        summary=analysis.summary,
    )


@router.get("/resumes/{resume_id}", response_model=ResumeDetailResponse)
def get_resume(resume_id: UUID, db: Session = Depends(get_db)) -> ResumeDetailResponse:
    resume = (
        db.query(Resume)
        .options(selectinload(Resume.analyses))
        .filter(Resume.id == resume_id)
        .first()
    )
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    latest = resume.analyses[0] if resume.analyses else None
    latest_analysis = None
    if latest:
        latest_analysis = ResumeAnalysisResponse(
            score=latest.score,
            strengths=latest.strengths,
            weaknesses=latest.weaknesses,
            suggestions=latest.suggestions,
            missing_skills=latest.missing_skills,
            summary=latest.summary,
        )

    return ResumeDetailResponse(
        resume_id=resume.id,
        filename=resume.filename,
        content_type=resume.content_type,
        file_path=resume.file_path,
        upload_time=resume.upload_time,
        cleaned_text_preview=resume.cleaned_text[:500],
        latest_analysis=latest_analysis,
    )
