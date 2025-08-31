import os
from flask import Flask, render_template, request, redirect, url_for, session
from utils.resume_parser import parse_resume, evaluate_resume
from utils.ai_interview import generate_round1_questions, generate_round2_questions, score_mcq_answers, score_short_answers

app = Flask(__name__)
app.secret_key = "change-me-for-prod"

BASE_DIR = os.getcwd()
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

ALLOWED_EXT = {"pdf", "docx"}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        if "resume" not in request.files:
            return "No resume uploaded (field 'resume' not found).", 400
        file = request.files["resume"]
        if file.filename == "":
            return "No file selected", 400
        if not allowed_file(file.filename):
            return "Unsupported file type. Upload PDF or DOCX.", 400

        # Save uploaded file
        filename = file.filename
        save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(save_path)

        # Parse resume
        text, err = parse_resume(save_path)
        if err:
            return err, 400

        # Evaluate resume (required skills + list of skills found)
        resume_eval = evaluate_resume(text)

        # Prepare round1 questions from skills found in resume (resume_skills)
        round1 = generate_round1_questions(resume_eval.get("resume_skills", []))
        # Prepare empty placeholders for round answers
        session["resume_text"] = text
        session["resume_eval"] = resume_eval
        session["round1_mcq"] = round1["mcq"]
        session["round1_short"] = round1["short"]
        session.modified = True

        return redirect(url_for("round1"))

    return render_template("index.html")


@app.route("/round1", methods=["GET", "POST"])
def round1():
    if "resume_eval" not in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        # Collect MCQ answers
        mcq_count = len(session.get("round1_mcq", []))
        mcq_answers = [request.form.get(f"mcq{idx}", "").strip() for idx in range(mcq_count)]

        # Collect short answers
        short_count = len(session.get("round1_short", []))
        short_answers = [request.form.get(f"short{idx}", "").strip() for idx in range(short_count)]

        session["round1_mcq_answers"] = mcq_answers
        session["round1_short_answers"] = short_answers

        # Generate Round2 (role-based) using required skills from resume_eval
        required_skills = session["resume_eval"].get("required_skills", [])
        round2 = generate_round2_questions(required_skills)
        session["round2_mcq"] = round2["mcq"]
        session["round2_short"] = round2["short"]

        return redirect(url_for("round2"))

    return render_template("interview.html",
                           round_title="Round 1 - Resume Verification",
                           mcqs=session.get("round1_mcq", []),
                           shorts=session.get("round1_short", []))


@app.route("/round2", methods=["GET", "POST"])
def round2():
    if "resume_eval" not in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        mcq_count = len(session.get("round2_mcq", []))
        mcq_answers = [request.form.get(f"mcq{idx}", "").strip() for idx in range(mcq_count)]

        short_count = len(session.get("round2_short", []))
        short_answers = [request.form.get(f"short{idx}", "").strip() for idx in range(short_count)]

        session["round2_mcq_answers"] = mcq_answers
        session["round2_short_answers"] = short_answers

        return redirect(url_for("results"))

    return render_template("interview.html",
                           round_title="Round 2 - Role-based Technical",
                           mcqs=session.get("round2_mcq", []),
                           shorts=session.get("round2_short", []))


@app.route("/results", methods=["GET"])
def results():
    if "resume_eval" not in session:
        return redirect(url_for("index"))

    resume_eval = session["resume_eval"]

    # Round1 scoring
    r1_mcq_qs = session.get("round1_mcq", [])
    r1_mcq_ans = session.get("round1_mcq_answers", [])
    r1_short_qs = session.get("round1_short", [])
    r1_short_ans = session.get("round1_short_answers", [])

    r1_mcq_score = score_mcq_answers(r1_mcq_qs, r1_mcq_ans) if r1_mcq_qs else {"percentage": 0, "details": []}
    r1_short_score = score_short_answers(r1_short_qs, r1_short_ans) if r1_short_qs else {"percentage": 0, "details": []}

    # Round2 scoring
    r2_mcq_qs = session.get("round2_mcq", [])
    r2_mcq_ans = session.get("round2_mcq_answers", [])
    r2_short_qs = session.get("round2_short", [])
    r2_short_ans = session.get("round2_short_answers", [])

    r2_mcq_score = score_mcq_answers(r2_mcq_qs, r2_mcq_ans) if r2_mcq_qs else {"percentage": 0, "details": []}
    r2_short_score = score_short_answers(r2_short_qs, r2_short_ans) if r2_short_qs else {"percentage": 0, "details": []}

    # Combine numeric scores (weights adjustable)
    resume_score = resume_eval.get("resume_score", 0)
    round1_score = (r1_mcq_score.get("percentage",0) * 0.5) + (r1_short_score.get("percentage",0) * 0.5)
    round2_score = (r2_mcq_score.get("percentage",0) * 0.6) + (r2_short_score.get("percentage",0) * 0.4)
    final_score = (resume_score * 0.3) + (round1_score * 0.3) + (round2_score * 0.4)

    # Decision logic
    missing = resume_eval.get("missing_skills", [])
    if missing:
        decision = {"status":"Rejected", "reason": f"Missing required skills: {', '.join(missing)}", "eligible_for_hr": False}
    else:
        if final_score >= 70:
            decision = {"status":"Selected", "reason": f"Final score {final_score:.2f}%", "eligible_for_hr": True}
        else:
            decision = {"status":"Rejected", "reason": f"Low final score {final_score:.2f}%", "eligible_for_hr": False}

    context = {
        "resume_score": round(resume_score,2),
        "round1": {"mcq": r1_mcq_score, "short": r1_short_score, "combined": round(round1_score,2)},
        "round2": {"mcq": r2_mcq_score, "short": r2_short_score, "combined": round(round2_score,2)},
        "final_score": round(final_score,2),
        "decision": decision,
        "resume_eval": resume_eval
    }

    return render_template("results.html", **context)


if __name__ == "__main__":
    app.run(debug=True)
