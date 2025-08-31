import os
import PyPDF2
import docx
import re
import json

QUIZ_BANK_PATH = os.path.join(os.getcwd(), "quiz_bank.json")

def extract_text_from_pdf(file_path):
    text = ""
    with open(file_path, "rb") as f:
        reader = PyPDF2.PdfReader(f)
        for page in reader.pages:
            text += page.extract_text() or ""
    return text

def extract_text_from_docx(file_path):
    doc = docx.Document(file_path)
    return "\n".join([p.text for p in doc.paragraphs])

def parse_resume(file_path):
    """
    returns (text, error_message) ; error_message is None on success
    """
    if not os.path.exists(file_path):
        return None, "Resume file not found."

    lower = file_path.lower()
    try:
        if lower.endswith(".pdf"):
            text = extract_text_from_pdf(file_path)
        elif lower.endswith(".docx"):
            text = extract_text_from_docx(file_path)
        else:
            return None, "Unsupported file type. Please upload PDF or DOCX."
    except Exception as e:
        return None, f"Error reading file: {e}"

    if not text or not text.strip():
        return None, "No readable text found in resume. Upload a text-based PDF or DOCX."

    # normalize whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text, None

def get_skills_from_text(text, bank_path=QUIZ_BANK_PATH):
    """
    Scan text for known skills listed in quiz_bank.json keys.
    Returns list of matched skills (exact keys).
    """
    if not os.path.exists(bank_path):
        return []

    with open(bank_path, "r", encoding="utf-8") as f:
        bank = json.load(f)

    tl = text.lower()
    matched = []
    for skill in bank.keys():
        # word-boundary match
        if re.search(rf"\b{re.escape(skill.lower())}\b", tl):
            matched.append(skill)
    return matched

def evaluate_resume(text, company_rules_path="company_rules.json"):
    """
    Returns dict:
     - role
     - required_skills
     - skills_found (required skills present)
     - missing_skills (required skills absent)
     - resume_score (0-100 based on required skills)
     - resume_skills (all recognized skills found in resume from quiz_bank)
    """
    if not os.path.exists(company_rules_path):
        raise FileNotFoundError("company_rules.json not found")

    with open(company_rules_path, "r", encoding="utf-8") as f:
        rules = json.load(f)

    required = rules.get("required_skills", [])
    tl = text.lower()

    found_req = []
    missing_req = []
    for s in required:
        if re.search(rf"\b{re.escape(s.lower())}\b", tl):
            found_req.append(s)
        else:
            missing_req.append(s)

    resume_score = (len(found_req) / len(required) * 100) if required else 0

    # also find all known skills by scanning quiz bank
    resume_skills = get_skills_from_text(text)

    return {
        "role": rules.get("role", ""),
        "required_skills": required,
        "skills_found": found_req,
        "missing_skills": missing_req,
        "resume_score": round(resume_score, 2),
        "resume_skills": resume_skills
    }
