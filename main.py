from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import shutil
import uuid
import os
import sqlite3
import asyncio
from typing import List

import fitz  # PyMuPDF for PDF text extraction
import docx  # python-docx for DOCX text extraction

from resume_parser import parse_resume, hard_match_score, semantic_match_score

app = FastAPI()

# Define consistent DB path
DB_PATH = os.path.join(os.path.dirname(__file__), 'dataset', 'mydatabase.db')

def init_db():
    # Create dataset directory if it doesn't exist
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # Tables for JDs, Resumes, Evaluations
    c.execute('''CREATE TABLE IF NOT EXISTS job_descriptions (
                    id TEXT PRIMARY KEY,
                    filename TEXT,
                    raw_text TEXT,
                    role_title TEXT,
                    must_have_skills TEXT,
                    good_to_have_skills TEXT,
                    qualifications TEXT
                )''')
    c.execute('''CREATE TABLE IF NOT EXISTS resumes (
                    id TEXT PRIMARY KEY,
                    filename TEXT,
                    raw_text TEXT,
                    parsed_skills TEXT,
                    parsed_experience TEXT,
                    parsed_education TEXT
                )''')
    c.execute('''CREATE TABLE IF NOT EXISTS evaluations (
                    id TEXT PRIMARY KEY,
                    jd_id TEXT,
                    resume_id TEXT,
                    hard_score REAL,
                    semantic_score REAL,
                    final_score REAL,
                    verdict TEXT,
                    missing_skills TEXT,
                    suggestions TEXT,
                    status TEXT,
                    FOREIGN KEY(jd_id) REFERENCES job_descriptions(id),
                    FOREIGN KEY(resume_id) REFERENCES resumes(id)
                )''')
    conn.commit()
    conn.close()

init_db()

# Save uploaded file helper
def save_upload_file(file: UploadFile, folder="uploads"):
    os.makedirs(folder, exist_ok=True)
    ext = file.filename.split('.')[-1]
    unique_id = str(uuid.uuid4())
    filename = f"{unique_id}.{ext}"
    path = os.path.join(folder, filename)
    with open(path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return unique_id, filename, path

# Extract text from PDF using PyMuPDF
def extract_text_from_pdf(file_path: str) -> str:
    doc = fitz.open(file_path)
    text = ""
    for page in doc:
        text += page.get_text()
    doc.close()
    return text

# Extract text from DOCX using python-docx
def extract_text_from_docx(file_path: str) -> str:
    doc = docx.Document(file_path)
    full_text = []
    for para in doc.paragraphs:
        full_text.append(para.text)
    return "\n".join(full_text)

# Extract raw text based on file extension
def extract_text(file_path: str) -> str:
    ext = file_path.split('.')[-1].lower()
    if ext == 'pdf':
        return extract_text_from_pdf(file_path)
    elif ext == 'docx':
        return extract_text_from_docx(file_path)
    else:
        return ""

# Simple JD parsing function (you can enhance this)
def parse_jd_content(raw_text):
    """
    Simple JD parsing - you can enhance this with NLP
    Returns: role_title, must_have_skills, good_to_have_skills, qualifications
    """
    # Basic keyword-based extraction (enhance as needed)
    lines = raw_text.lower().split('\n')
    
    role_title = "Software Developer"  # Default or extract from text
    must_have = []
    good_to_have = []
    qualifications = []
    
    # Look for common skill keywords
    skill_keywords = ['python', 'java', 'sql', 'javascript', 'react', 'node', 'aws', 'docker', 'kubernetes']
    for line in lines:
        for skill in skill_keywords:
            if skill in line:
                if any(word in line for word in ['required', 'must', 'essential']):
                    must_have.append(skill.title())
                elif any(word in line for word in ['preferred', 'nice', 'plus']):
                    good_to_have.append(skill.title())
                else:
                    must_have.append(skill.title())
    
    # Remove duplicates
    must_have = list(set(must_have))
    good_to_have = list(set(good_to_have))
    
    return role_title, must_have, good_to_have, ["Bachelor's Degree"]

# Background task for parsing JD
def parse_jd_task(jd_id: str, file_path: str, file_type: str):
    try:
        # Extract raw text
        raw_text = extract_text(file_path)
        
        # Parse JD content
        role_title, must_have, good_to_have, qualifications = parse_jd_content(raw_text)
        
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('''
            UPDATE job_descriptions 
            SET raw_text=?, role_title=?, must_have_skills=?, good_to_have_skills=?, qualifications=?
            WHERE id=?
        ''', (raw_text, role_title, ','.join(must_have), ','.join(good_to_have), ','.join(qualifications), jd_id))
        conn.commit()
        conn.close()
        print(f"JD {jd_id} parsed successfully")
    except Exception as e:
        print(f"Error parsing JD {jd_id}: {e}")

# Background task for parsing Resume
def parse_resume_task(resume_id: str, file_path: str, file_type: str):
    try:
        # Extract raw text
        raw_text = extract_text(file_path)
        
        # Use parse_resume function with raw text
        parsed_data = parse_resume(raw_text)  # Pass raw text, not file path
        
        parsed_skills = ",".join(parsed_data.get("skills", []))
        parsed_experience = ",".join(parsed_data.get("experience", []))
        parsed_education = ",".join(parsed_data.get("education", []))

        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('''
            UPDATE resumes SET raw_text=?, parsed_skills=?, parsed_experience=?, parsed_education=?
            WHERE id=?
        ''', (raw_text, parsed_skills, parsed_experience, parsed_education, resume_id))
        conn.commit()
        conn.close()
        print(f"Resume {resume_id} parsed successfully")
    except Exception as e:
        print(f"Error parsing resume {resume_id}: {e}")

# Background task for relevance evaluation
def evaluate_relevance_task(eval_id: str):
    print(f"Starting evaluation task for ID: {eval_id}") # ADD THIS
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT jd_id, resume_id FROM evaluations WHERE id=?", (eval_id,))
        row = c.fetchone()
        if not row:
            print(f"Evaluation {eval_id} not found.") # ADD THIS
            conn.close()
            return
        jd_id, resume_id = row

        # Fetch data
        c.execute("SELECT raw_text, must_have_skills, good_to_have_skills FROM job_descriptions WHERE id=?", (jd_id,))
        jd_row = c.fetchone()
        c.execute("SELECT raw_text, parsed_skills FROM resumes WHERE id=?", (resume_id,))
        resume_row = c.fetchone()

        if not jd_row or not resume_row:
            print(f"JD or Resume data missing for evaluation {eval_id}") # ADD THIS
            c.execute("UPDATE evaluations SET status=? WHERE id=?", ("failed", eval_id))
            conn.commit()
            conn.close()
            return

        jd_text, must_have_str, good_to_have_str = jd_row
        resume_text, resume_skills_str = resume_row

        # Add print statements to track progress
        print(f"JD text length: {len(jd_text or '')}")
        print(f"Resume text length: {len(resume_text or '')}")

        must_have_skills = [s.strip() for s in must_have_str.split(",") if s.strip()] if must_have_str else []
        good_to_have_skills = [s.strip() for s in good_to_have_str.split(",") if s.strip()] if good_to_have_str else []
        resume_skills = [s.strip() for s in resume_skills_str.split(",") if s.strip()] if resume_skills_str else []

        print(f"Must have: {must_have_skills}")
        print(f"Good to have: {good_to_have_skills}")
        print(f"Resume skills: {resume_skills}")

        # Calculate scores
        hard_score = hard_match_score(resume_skills, must_have_skills, good_to_have_skills)
        print(f"Hard score calculated: {hard_score}") # ADD THIS

        semantic_score = semantic_match_score(resume_text, jd_text)
        print(f"Semantic score calculated: {semantic_score}") # ADD THIS

        final_score = (hard_score * 0.6) + (semantic_score * 0.4)
        # ... rest of the function

    except Exception as e:
        print(f"Error in evaluation {eval_id}: {e}") # ADD THIS
        # ... rest of the error handling
@app.post("/upload_jd")
async def upload_jd(file: UploadFile = File(...), background_tasks: BackgroundTasks = None):
    try:
        jd_id, filename, path = save_upload_file(file)
        # Insert JD record with empty fields
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('INSERT INTO job_descriptions (id, filename, raw_text, role_title, must_have_skills, good_to_have_skills, qualifications) VALUES (?, ?, ?, ?, ?, ?, ?)',
                  (jd_id, filename, None, None, None, None, None))
        conn.commit()
        conn.close()

        # Schedule parsing in background
        if background_tasks:
            background_tasks.add_task(parse_jd_task, jd_id, path, filename.split('.')[-1])

        return {"jd_id": jd_id, "filename": filename, "status": "parsing_started"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error uploading JD: {str(e)}")

@app.post("/upload_resume")
async def upload_resume(file: UploadFile = File(...), background_tasks: BackgroundTasks = None):
    try:
        resume_id, filename, path = save_upload_file(file)
        # Insert resume record with empty fields
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('INSERT INTO resumes (id, filename, raw_text, parsed_skills, parsed_experience, parsed_education) VALUES (?, ?, ?, ?, ?, ?)',
                  (resume_id, filename, None, None, None, None))
        conn.commit()
        conn.close()

        # Schedule parsing in background
        if background_tasks:
            background_tasks.add_task(parse_resume_task, resume_id, path, filename.split('.')[-1])

        return {"resume_id": resume_id, "filename": filename, "status": "parsing_started"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error uploading resume: {str(e)}")

@app.post("/evaluate")
async def evaluate(jd_id: str = Form(...), resume_id: str = Form(...), background_tasks: BackgroundTasks = None):
    try:
        eval_id = str(uuid.uuid4())
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('INSERT INTO evaluations (id, jd_id, resume_id, status) VALUES (?, ?, ?, ?)', (eval_id, jd_id, resume_id, "queued"))
        conn.commit()
        conn.close()

        if background_tasks:
            background_tasks.add_task(evaluate_relevance_task, eval_id)

        return {"evaluation_id": eval_id, "status": "queued"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error starting evaluation: {str(e)}")

@app.get("/evaluation_results/{eval_id}")
async def get_evaluation_results(eval_id: str):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT * FROM evaluations WHERE id=?', (eval_id,))
    row = c.fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(status_code=404, detail="Evaluation not found")

    (id_, jd_id, resume_id, hard_score, semantic_score, final_score, verdict, missing_skills, suggestions, status) = row
    return {
        "evaluation_id": id_,
        "jd_id": jd_id,
        "resume_id": resume_id,
        "hard_score": hard_score,
        "semantic_score": semantic_score,
        "final_score": final_score,
        "verdict": verdict,
        "missing_skills": missing_skills,
        "suggestions": suggestions,
        "status": status
    }

@app.get("/")
async def root():
    return {"message": "Resume Relevance Check System API"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)