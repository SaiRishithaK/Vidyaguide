import requests

BASE = 'http://localhost:8000'

# ensure there is a test user; signup will 400 if already exists
email = 'testuser@example.com'
password = 'secret123'
try:
    resp = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": password})
    resp.raise_for_status()
    token = resp.json()['access_token']
    print('created user, token obtained')
except requests.HTTPError as e:
    if e.response.status_code == 400:
        # already exists, just login
        resp = requests.post(f"{BASE}/auth/login", data={"username": email, "password": password})
        resp.raise_for_status()
        token = resp.json()['access_token']
        print('logged in existing user')
    else:
        raise

headers = {"Authorization": f"Bearer {token}"}

# seed via API by calling questions endpoint (which triggers seeder)
topics = ['python','c','java','cpp','ds','dbms','web']
for topic in topics:
    res = requests.get(f"{BASE}/quiz/questions", params={'topic': topic})
    try:
        count = len(res.json().get('questions', []))
    except Exception:
        count = '<no json>'
    print(topic, res.status_code, count)

# take one quiz and submit answers
def take_quiz(topic: str):
    qs = requests.get(f"{BASE}/quiz/questions", params={'topic': topic}).json()['questions']
    answers = [{'question_id': q['id'], 'selected_index': 0} for q in qs]
    res = requests.post(f"{BASE}/quiz/submit", json={'topic': topic, 'answers': answers}, headers=headers)
    print('submit', topic, res.status_code)
    try:
        print(res.json())
    except Exception:
        print('no json body, text:', res.text)

if __name__ == '__main__':
    take_quiz('python')
