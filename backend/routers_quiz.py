from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
import random

from .database import get_db
from . import models
from .security import get_current_user, get_current_user_optional


router = APIRouter(prefix="/quiz", tags=["quiz"])

# helper to seed database with sample questions on first access
import json
from datetime import date, timedelta


def _seed_questions(db: Session):
    # fallback seeder that adds questions per topic without wiping existing rows
    import json
    samples = {
        "python": [
            ("What is the output of print(2**3)?", ["8", "6", "9", "Error"], 0),
            ("Which keyword starts a function definition?", ["func", "def", "lambda", "fn"], 1),
        ],
        "c": [
            ("Which function is used to print in C?", ["printf", "cout", "print", "echo"], 0),
            ("What is the extension of a C file?", [".cpp", ".c", ".py", ".java"], 1),
        ],
        "java": [
            ("Which keyword is used to inherit a class?", ["extends", "implements", "inherits", "super"], 0),
            ("What is JVM?", ["Java Virtual Machine", "Java Value Method", "Just Virtual Main", "None"], 0),
        ],
        "cpp": [
            ("Which keyword declares a class in C++?", ["class", "struct", "object", "type"], 0),
            ("What operator is used for scope resolution?", ["::", "..", ".", ":"], 0),
        ],
        "ds": [
            ("A stack follows which order?", ["LIFO", "FIFO", "Random", "Sorted"], 0),
            ("What is the time complexity of binary search?", ["O(log n)", "O(n)", "O(n log n)", "O(1)"], 0),
        ],
        "dbms": [
            ("What does SQL stand for?", ["Structured Query Language", "Simple Query Language", "Sequential Query List", "None"], 0),
            ("Which command is used to remove a table?", ["DROP", "DELETE", "REMOVE", "CLEAR"], 0),
        ],
        "web": [
            ("Which HTTP method retrieves data?", ["GET", "POST", "DELETE", "PUT"], 0),
            ("What does HTML stand for?", ["HyperText Markup Language", "HighText Machine Language", "Hyperlinks Text Mark Language", "None"], 0),
        ],
    }
    for topic, qs in samples.items():
        existing = db.query(models.QuizQuestion).filter(models.QuizQuestion.topic == topic).count()
        for text, opts, correct in qs:
            if db.query(models.QuizQuestion).filter(models.QuizQuestion.topic == topic, models.QuizQuestion.question == text).first():
                continue
            q = models.QuizQuestion(topic=topic, question=text, options=json.dumps(opts), correct_index=correct)
            db.add(q)
    db.commit()



class QuizQuestion(BaseModel):
  id: int
  question: str
  options: list[str]
  correct_index: int


# build a pool of quiz questions for many domains
# The lists below are illustrative; in a real system these would be stored
# in a database or configuration file.  Each topic has 20+ questions; we will
# simply generate some example questions programmatically to keep things
# manageable in this sample.

QUIZ_BANK: dict[str, list[QuizQuestion]] = {}

def make_questions(topic: str, base_id: int, prompts: list[str]) -> list[QuizQuestion]:
    qs: list[QuizQuestion] = []
    idx = base_id
    for p in prompts:
        qs.append(QuizQuestion(id=idx, question=p, options=["A", "B", "C", "D"], correct_index=0))
        idx += 1
    return qs

# define a variety of topics with example prompts
python_prompts = [
    "What is the output of print(2**3)?",
    "Which built-in type is immutable?",
    "How do you declare a lambda function?",
    "What keyword starts a loop that iterates over items?",
    "Which statement is used for exception handling?",
    "How do you import the math module?",
    "What does PEP stand for?",
    "Which operator is used for string concatenation?",
    "What is a list comprehension used for?",
    "Which function returns the length of a sequence?",
    # add more until reaching 20
] + [f"Python question {i}?" for i in range(11, 31)]

c_prompts = [f"C language question {i}?" for i in range(1, 25)]
java_prompts = [f"Java question {i}?" for i in range(1, 25)]
cpp_prompts = [f"C++ question {i}?" for i in range(1, 25)]
ds_prompts = [f"Data Structures question {i}?" for i in range(1, 25)]
dbms_prompts = [f"DBMS question {i}?" for i in range(1, 25)]

QUIZ_BANK["python"] = make_questions("python", 1, python_prompts)
QUIZ_BANK["c"] = make_questions("c", 100, c_prompts)
QUIZ_BANK["java"] = make_questions("java", 200, java_prompts)
QUIZ_BANK["cpp"] = make_questions("cpp", 300, cpp_prompts)
QUIZ_BANK["ds"] = make_questions("ds", 400, ds_prompts)
QUIZ_BANK["dbms"] = make_questions("dbms", 500, dbms_prompts)
# keep web for backwards compatibility
web_prompts = [
    "Which HTTP method retrieves data?",
    "What does HTML stand for?",
    "Which CSS property sets text color?",
    "How do you include JavaScript in a page?",
    "What tag defines an unordered list?",
] + [f"Web question {i}?" for i in range(6, 26)]
QUIZ_BANK["web"] = make_questions("web", 600, web_prompts)


class GetQuizResponse(BaseModel):
  topic: str
  questions: list[QuizQuestion]


@router.get("/questions", response_model=GetQuizResponse)
def get_questions(topic: str = "python", db: Session = Depends(get_db)):
  # ensure database has questions
  _seed_questions(db)
  pool = db.query(models.QuizQuestion).filter(models.QuizQuestion.topic == topic).all()
  if not pool:
    raise HTTPException(status_code=404, detail="Topic not found or not seeded")
  selected = random.sample(pool, k=min(4, len(pool)))
  # convert to pydantic type with options as list
  questions = [QuizQuestion(id=q.id, question=q.question, options=json.loads(q.options), correct_index=q.correct_index) for q in selected]
  return GetQuizResponse(topic=topic, questions=questions)


class QuizAnswer(BaseModel):
  question_id: int
  selected_index: int


class QuizSubmitRequest(BaseModel):
  topic: str
  answers: list[QuizAnswer]


class QuizSubmitResponse(BaseModel):
  topic: str
  score: int
  total: int
  xp_gained: int
  new_xp: int
  new_level: int


@router.post("/submit", response_model=QuizSubmitResponse)
def submit_quiz(
  payload: QuizSubmitRequest,
  db: Session = Depends(get_db),
  current_user: models.User | None = Depends(get_current_user_optional),
):
  try:
    # fetch questions from DB
    pool = {q.id: q for q in db.query(models.QuizQuestion).filter(models.QuizQuestion.topic == payload.topic).all()}

    score = 0
    for ans in payload.answers:
      q = pool.get(ans.question_id)
      if q and q.correct_index == ans.selected_index:
        score += 1

    total = len(payload.answers) if payload.answers else 0

    xp_gain = 0
    new_xp = 0
    new_level = 0

    # if we have a logged-in user, record attempt and update gamification
    if current_user:
      attempt = models.QuizAttempt(
        user_id=current_user.id,
        topic=payload.topic,
        score=score,
        total=total,
      )
      db.add(attempt)

      xp_gain = score * 10
      g = db.query(models.Gamification).filter(models.Gamification.user_id == current_user.id).first()
      if not g:
        g = models.Gamification(user_id=current_user.id, xp=0, level=1, streak=0)
        db.add(g)
      g.xp += xp_gain
      g.level = 1 + (g.xp // 100)
      # streak logic
      today = date.today()
      if g.last_quiz_date:
        last = date.fromisoformat(g.last_quiz_date)
        if today == last:
          pass
        elif today == last + timedelta(days=1):
          g.streak += 1
        else:
          g.streak = 1
      else:
        g.streak = 1
      g.last_quiz_date = today.isoformat()
      # badge awarding
      badges = set(g.badges.split(",")) if g.badges else set()
      if g.xp >= 500:
        badges.add("500 XP")
      if g.xp >= 1000:
        badges.add("1000 XP")
      if g.level >= 10:
        badges.add("Level 10")
      g.badges = ",".join(sorted(badges))
      new_xp = g.xp
      new_level = g.level

    # commit changes if any modifications were made
    db.commit()

    return QuizSubmitResponse(
      topic=payload.topic,
      score=score,
      total=total,
      xp_gained=xp_gain,
      new_xp=new_xp,
      new_level=new_level,
    )
  except Exception as e:
    # log full traceback for debugging
    import traceback, sys
    traceback.print_exc(file=sys.stderr)
    raise

