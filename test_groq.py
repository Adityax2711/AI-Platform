import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found")

client = Groq(api_key=api_key)

model_name = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

response = client.chat.completions.create(
    model=model_name,
    messages=[
        {
            "role": "user",
            "content": "You are HireAI. Explain how you can improve a resume in 3 points."
        }
    ],
    temperature=0.3
)

print(response.choices[0].message.content)