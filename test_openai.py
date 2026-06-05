import os
import json
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv('backend/.env')

api_key = os.getenv('OPENAI_API_KEY')
print(f"API Key present: {bool(api_key)}")
print(f"API Key length: {len(api_key) if api_key else 0}")

if not api_key:
    print("ERROR: OPENAI_API_KEY not found in .env")
    exit(1)

try:
    client = OpenAI(api_key=api_key)
    
    # Simple test
    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": "say test in JSON: {\"message\": \"test\"}"}],
        temperature=0.7,
        max_tokens=100
    )
    
    print("✓ OpenAI API working!")
    print(f"Response: {response.choices[0].message.content}")
    
except Exception as e:
    print(f"✗ Error: {type(e).__name__}: {str(e)}")
