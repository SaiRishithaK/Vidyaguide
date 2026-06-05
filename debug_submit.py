from backend.database import SessionLocal
from backend import models
from backend.routers_quiz import submit_quiz, QuizSubmitRequest

with SessionLocal() as db:
    user = db.query(models.User).filter(models.User.email=='testuser@example.com').first()
    print('user', user)
    payload = QuizSubmitRequest(topic='python', answers=[])
    try:
        result = submit_quiz(payload, db=db, current_user=user)
        print('result', result)
    except Exception as e:
        import traceback
        print('caught exception', type(e), e)
        traceback.print_exc()
