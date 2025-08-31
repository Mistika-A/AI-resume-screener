import json
import random
import re
import os

QUIZ_FILE = os.path.join(os.getcwd(), "quiz_bank.json")

def load_quiz_bank():
    with open(QUIZ_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def pick_mcqs_for_skill(bank, skill, max_per_skill=2):
    mcqs = bank.get(skill, {}).get("mcq", [])
    return random.sample(mcqs, min(len(mcqs), max_per_skill)) if mcqs else []

def pick_shorts_for_skill(bank, skill, max_per_skill=2):
    shorts = bank.get(skill, {}).get("short", [])
    return random.sample(shorts, min(len(shorts), max_per_skill)) if shorts else []

def generate_round1_questions(resume_skills):
    """
    Questions to verify the candidate's own resume claims.
    resume_skills: list of skill strings found in resume (from quiz_bank keys)
    returns dict { mcq: [...], short: [...] } where each item is a dict
    """
    bank = load_quiz_bank()
    mcq_list = []
    short_list = []
    for skill in resume_skills:
        mcq_list.extend(pick_mcqs_for_skill(bank, skill, max_per_skill=2))
        short_list.extend(pick_shorts_for_skill(bank, skill, max_per_skill=2))

    # fallback general short question
    if not mcq_list and not short_list:
        short_list.append({"q": "Tell us about your background and main skills.", "keywords": []})

    random.shuffle(mcq_list)
    random.shuffle(short_list)
    return {"mcq": mcq_list, "short": short_list}

def generate_round2_questions(required_skills):
    """
    Questions to test company-required skills.
    """
    bank = load_quiz_bank()
    mcq_list = []
    short_list = []
    for skill in required_skills:
        mcq_list.extend(pick_mcqs_for_skill(bank, skill, max_per_skill=3))
        short_list.extend(pick_shorts_for_skill(bank, skill, max_per_skill=3))

    if not mcq_list and not short_list:
        short_list.append({"q": "Explain OOP concepts (class, inheritance, polymorphism).", "keywords": ["class","inheritance","polymorphism","encapsulation"]})

    random.shuffle(mcq_list)
    random.shuffle(short_list)
    return {"mcq": mcq_list, "short": short_list}

# Scoring functions
def score_mcq_answers(mcq_questions, submitted_answers):
    details = []
    correct = 0
    for idx, q in enumerate(mcq_questions):
        expected = (q.get("answer") or "").strip()
        given = (submitted_answers[idx] if idx < len(submitted_answers) else "").strip()
        passed = bool(given and given.lower() == expected.lower())
        if passed:
            correct += 1
        details.append({"q": q.get("q"), "given": given, "expected": expected, "correct": passed})
    total = len(mcq_questions)
    percent = (correct / total * 100) if total else 0
    return {"total": total, "correct": correct, "percentage": round(percent,2), "details": details}

def score_short_answers(short_questions, submitted_answers):
    details = []
    passed_count = 0
    for idx, q in enumerate(short_questions):
        given = (submitted_answers[idx] if idx < len(submitted_answers) else "").strip()
        keywords = q.get("keywords", []) if q.get("keywords") else []
        found = 0
        for kw in keywords:
            if re.search(rf"\b{re.escape(kw.lower())}\b", (given or "").lower()):
                found += 1
        passed = (found > 0) if keywords else (len(given) > 0)
        if passed:
            passed_count += 1
        details.append({"q": q.get("q"), "given": given, "keywords_found": found, "passed": passed})
    total = len(short_questions)
    percent = (passed_count / total * 100) if total else 0
    return {"total": total, "passed": passed_count, "percentage": round(percent,2), "details": details}
