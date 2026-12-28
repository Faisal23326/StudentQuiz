import json
import os
import re
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

st.set_page_config(page_title="AI Quiz Generator", page_icon="🧠", layout="centered")
st.title("🧠 AI Quiz Generator")
st.caption("Generate interactive multiple-choice quizzes using Groq's free-tier models.")

# Sidebar configuration
with st.sidebar:
    st.header("Settings")
    api_key = st.text_input(
        "Groq API Key",
        value=os.getenv("GROQ_API_KEY", ""),
        type="password",
        help="Get a key from console.groq.com or set GROQ_API_KEY in a .env file.",
    )
    model = st.selectbox(
        "Model",
        options=[
            "openai/gpt-oss-20b",
            "openai/gpt-oss-120b",
            "qwen/qwen3.8-27b",
            "llama-3.1-8b-instant",
        ],
        index=0,
        help="Availability and rate limits depend on Groq's current free-tier catalog.",
    )
    num_questions = st.slider("Number of questions", min_value=3, max_value=10, value=5)
    difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)


def extract_json_array(text: str) -> list[dict]:
    """Parse JSON array safely even if wrapped in markdown code fences."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.MULTILINE)
    data = json.loads(cleaned)
    if not isinstance(data, list) or not data:
        raise ValueError("Model did not return a non-empty JSON list.")
    return data


def generate_quiz(client: Groq, model_name: str, topic: str, count: int, level: str) -> list[dict]:
    prompt = f"""
Create {count} multiple-choice quiz questions about "{topic}" at {level} difficulty.
Return ONLY a valid JSON array. Do not include commentary or markdown fences.
Each item must match this exact schema:
{{
  "question": "string",
  "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
  "answer": "A) ...",
  "explanation": "short explanation"
}}
"""
    response = client.chat.completions.create(
        model=model_name,
        temperature=0.4,
        messages=[
            {"role": "system", "content": "You are a precise quiz generator that outputs strict JSON."},
            {"role": "user", "content": prompt},
        ],
    )
    content = response.choices[0].message.content or ""
    return extract_json_array(content)


# Session state
if "quiz" not in st.session_state:
    st.session_state.quiz = None
if "submitted" not in st.session_state:
    st.session_state.submitted = False

topic = st.text_input("Quiz topic", placeholder="e.g., Central banking basics, Python lists, World history")

if st.button("Generate Quiz", type="primary"):
    if not api_key.strip():
        st.error("Please enter your Groq API key in the sidebar or set GROQ_API_KEY in .env.")
    elif not topic.strip():
        st.warning("Please enter a quiz topic first.")
    else:
        with st.spinner("Generating quiz..."):
            try:
                groq_client = Groq(api_key=api_key.strip())
                st.session_state.quiz = generate_quiz(
                    groq_client, model, topic.strip(), num_questions, difficulty
                )
                st.session_state.submitted = False
            except Exception as exc:
                st.error(f"Failed to generate quiz: {exc}")

# Render quiz
quiz = st.session_state.quiz
if quiz:
    st.divider()
    user_answers = {}

    for idx, item in enumerate(quiz):
        st.subheader(f"Q{idx + 1}. {item['question']}")
        user_answers[idx] = st.radio(
            "Select an answer:",
            options=item["options"],
            key=f"q_{idx}",
            label_visibility="collapsed",
        )

    if st.button("Submit Answers"):
        st.session_state.submitted = True

    if st.session_state.submitted:
        score = 0
        st.divider()
        st.header("Results")
        for idx, item in enumerate(quiz):
            picked = user_answers.get(idx, "")
            correct = item["answer"]
            is_right = picked.strip()[:1].upper() == correct.strip()[:1].upper()
            if is_right:
                score += 1
                st.success(f"Q{idx + 1}: Correct ({correct})")
            else:
                st.error(f"Q{idx + 1}: Your answer: {picked} | Correct: {correct}")
            if item.get("explanation"):
                st.caption(item["explanation"])
        st.metric("Score", f"{score} / {len(quiz)}")