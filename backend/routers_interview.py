import json
from typing import Any

from flask import json
import httpx
#from google import genai
#from google.genai import types
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from . import models
from .security import get_current_user


router = APIRouter(prefix="/interview", tags=["interview"])
#genai.configure(api_key=settings.GOOGLE_API_KEY)

class StartInterviewRequest(BaseModel):
    role: str
    mode: str = "technical"  # or "hr"


class InterviewTurn(BaseModel):
    question: str
    #answer: str
    #feedback: str | None = ""
    score: float | None = 0


class InterviewResponse(BaseModel):
    next_question: str
    feedback: str
    overall_score: float
    history: list[InterviewTurn]


from google import genai
#from google.genai import types

client = genai.Client(api_key=settings.GOOGLE_API_KEY)
available_models = client.models.list()
for m in available_models:
    print(m.name)

async def _call_gemini_chat(system_prompt: str, messages: list[dict]) -> str:
    api_key = settings.GOOGLE_API_KEY or settings.GEMINI_API_KEY
    if not api_key:
        raise HTTPException(status_code=500, detail="Gemini API key not configured.")

    client = genai.Client(api_key=api_key)

    # Convert conversation to plain text
    conversation_text = system_prompt + "\n\n"
    for msg in messages:
        conversation_text += f"{msg['role'].upper()}: {msg['content']}\n"

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=conversation_text,
    )

    return response.text

@router.post("/start", response_model=InterviewResponse)
async def start_interview(
    payload: StartInterviewRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    system_prompt = (
    "You are a structured mock interview simulator.\n"
    "Ask one question at a time.\n"
    "Respond STRICTLY in valid JSON.\n"
    "Format:\n"
    "{\n"
    "  \"next_question\": \"...\",\n"
    "  \"feedback\": \"...\",\n"
    "  \"overall_score\": 0-10,\n"
    "  \"history\": [\n"
    "    {\"question\": \"...\", \"answer\": \"...\", \"feedback\": \"...\", \"score\": 0-10}\n"
    "  ]\n"
    "}\n"
)
    user_msg = f"Start a {payload.mode} interview for the role: {payload.role}."

    content = await _call_gemini_chat(system_prompt, [{"role": "user", "content": user_msg}])

    import json
    import re
    import json

    # 1️⃣ Clean markdown first (outside try)
    cleaned = content.strip()

    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\n?", "", cleaned)
        cleaned = re.sub(r"\n?```$", "", cleaned)
    
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="Failed to parse AI interview response.")

    interview_row = models.Interview(
        user_id=current_user.id,
        role=payload.role,
        mode=payload.mode,
        transcript=content,
    )
    db.add(interview_row)
    db.commit()

    return InterviewResponse(
        next_question=data.get("next_question", ""),
        feedback=data.get("feedback", ""),
        overall_score=data.get("overall_score", 0),
        history=[InterviewTurn(**t) for t in data.get("history", [])],
    )

class AnswerRequest(BaseModel):
    role: str
    mode: str
    question: str
    answer: str
    history: list[InterviewTurn]


@router.post("/answer", response_model=InterviewResponse)
async def answer_interview(
    payload: AnswerRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    #system_prompt = """
#You are a structured mock interview simulator.

#You MUST respond ONLY with valid JSON.
#Return JSON with:
#{
 # "next_question": string,
 # "feedback": string,
 # "overall_score": number,
 # "history": [ ... ]
#}
    system_prompt = """
    You are a mock interview evaluator.
    When the candidate answers:
    1. Provide feedback.
    2. Give a score for THIS answer (0-10).
    3. Update the overall score (0-100).
    4. Ask the next question.

    Respond ONLY with valid JSON.
    Do NOT include markdown.
    Do NOT include explanations.

    Return exactly:

    {
    "feedback": "...",
    "question_score": 0,
    "overall_score": 0,
    "next_question": "..."
    }
    """

    conversation_text = f"""
Role: {payload.role}
Mode: {payload.mode}

Previous question: {payload.question}
Candidate answer: {payload.answer}

Continue the interview.
"""

    content = await _call_gemini_chat(system_prompt, [{"role": "user", "content": conversation_text}])

    import re
    import json

    cleaned = content.strip()

    # Remove ```json blocks
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\n?", "", cleaned)
        cleaned = re.sub(r"\n?```$", "", cleaned)

    data = json.loads(cleaned)

    try:
        data = json.loads(cleaned)
    except Exception as e:
        print("JSON ERROR:", cleaned)
        raise HTTPException(status_code=500, detail="AI response parsing failed")

    # Extract values safely
    next_question = data.get("next_question", "")
    feedback = data.get("feedback", "")
    overall_score = data.get("overall_score", 0)

    # If Gemini doesn't return question_score, default to 0
    question_score = data.get("question_score", 0)

    # Build history manually
    last_turn = InterviewTurn(
    question=payload.question,
    #answer=payload.answer,
    #feedback=feedback,   # optional if you want it inside history
    score=question_score,
    )

    return InterviewResponse(
    next_question=next_question,
    feedback=feedback,
    overall_score=overall_score,
    history=payload.history + [last_turn],
    )