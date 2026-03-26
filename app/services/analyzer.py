import json
from json import JSONDecodeError

import httpx
from fastapi import HTTPException, status

from app.core.config import settings


def build_resume_analysis_prompt(resume_text: str) -> str:
    return f"""
You are an expert resume reviewer.

Analyze the resume and provide:

1. Overall score (0-100)
2. Strengths
3. Weaknesses
4. Missing skills
5. Improvement suggestions

Respond ONLY in JSON format using this exact structure:
{{
  "score": 0,
  "summary": "short overall review",
  "strengths": ["strength 1", "strength 2"],
  "weaknesses": ["weakness 1", "weakness 2"],
  "missing_skills": ["skill 1", "skill 2"],
  "suggestions": ["suggestion 1", "suggestion 2"]
}}

Rules:
- Evaluate skills section, experience, projects, formatting, and ATS friendliness.
- The score must be a number between 0 and 100.
- Keep feedback specific and actionable.
- Do not include markdown fences.
- Do not include any text outside JSON.

Resume:
{resume_text}
""".strip()


async def analyze_resume_with_groq(resume_text: str) -> dict:
    if not settings.groq_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Groq API key is not configured",
        )

    headers = {
        "Authorization": f"Bearer {settings.groq_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.groq_model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": "You return structured JSON only."},
            {"role": "user", "content": build_resume_analysis_prompt(resume_text)},
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload)
            response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Groq API returned an error: {exc.response.text}",
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to connect to Groq API",
        ) from exc

    try:
        content = response.json()["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Groq returned an unexpected response format",
        ) from exc
    return _parse_llm_json(content)


def _parse_llm_json(content: str) -> dict:
    try:
        return json.loads(content)
    except JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(content[start : end + 1])
            except JSONDecodeError as exc:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Groq returned invalid JSON",
                ) from exc
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Groq returned invalid JSON")


def normalize_analysis(feedback: dict) -> dict:
    score = feedback.get("score", feedback.get("overall_score"))
    strengths = feedback.get("strengths", [])
    weaknesses = feedback.get("weaknesses", feedback.get("improvements", []))
    suggestions = feedback.get("suggestions", feedback.get("improvements", []))
    missing_skills = feedback.get("missing_skills", feedback.get("missing_keywords", []))

    return {
        "score": _coerce_score(score),
        "summary": str(feedback.get("summary", "")).strip(),
        "strengths": _coerce_list(strengths),
        "weaknesses": _coerce_list(weaknesses),
        "suggestions": _coerce_list(suggestions),
        "missing_skills": _coerce_list(missing_skills),
    }


def _coerce_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if value is None:
        return []
    text = str(value).strip()
    return [text] if text else []


def _coerce_score(value: object) -> int | None:
    try:
        score = int(float(value))
    except (TypeError, ValueError):
        return None
    return max(0, min(100, score))
