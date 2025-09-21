import fitz  # PyMuPDF
from docx import Document
import re
import spacy
from spacy.matcher import Matcher
from thefuzz import fuzz
from sentence_transformers import SentenceTransformer, util
import numpy as np

# Load models globally to avoid reloading
try:
    nlp = spacy.load("en_core_web_sm")
except IOError:
    print("Please install spacy English model: python -m spacy download en_core_web_sm")
    nlp = None

try:
    embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
except Exception as e:
    print(f"Error loading sentence transformer: {e}")
    embedding_model = None

# Extract text from PDF
def extract_text_from_pdf(file_path):
    doc = fitz.open(file_path)
    full_text = []
    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        text = page.get_text()
        full_text.append(text)
    return "\n".join(full_text)

# Extract text from DOCX
def extract_text_from_docx(file_path):
    doc = Document(file_path)
    full_text = []
    for para in doc.paragraphs:
        full_text.append(para.text)
    return "\n".join(full_text)

# Clean And Standardize Text
def clean_and_standardize_text(raw_text):
    lines = raw_text.splitlines()
    lines = [line.strip() for line in lines if line.strip()]

    from collections import Counter
    line_counts = Counter(lines)
    lines = [line for line in lines if line_counts[line] < 5]
    
    bullet_patterns = [r'^\u2022', r'^\*', r'^-', r'^\d+\.', r'^[a-zA-Z]\)']
    normalized_lines = []
    for line in lines:
        for pattern in bullet_patterns:
            if re.match(pattern, line):
                line = re.sub(pattern, '- ', line)
                break
        normalized_lines.append(line)
        
    cleaned_text = "\n".join(normalized_lines)
    cleaned_text = re.sub(r'\n{2,}', '\n', cleaned_text)  # Remove multiple newlines
    return cleaned_text

# Extract Entities
def extract_entities(text):
    if nlp is None:
        return {"skills": [], "education": [], "experience": []}
        
    matcher = Matcher(nlp.vocab)

    # Skills
    skill_patterns = [
        [{"LOWER": "python"}],
        [{"LOWER": "java"}],
        [{"LOWER": "machine"}, {"LOWER": "learning"}],
        [{"LOWER": "project"}, {"LOWER": "management"}],
        [{"LOWER": "data"}, {"LOWER": "analysis"}],
        [{"LOWER": "sql"}],
        [{"LOWER": "c++"}],
        [{"LOWER": "aws"}],
        [{"LOWER": "docker"}],
        [{"LOWER": "react"}],
        [{"LOWER": "node"}],
        [{"LOWER": "javascript"}],
        [{"LOWER": "html"}],
        [{"LOWER": "css"}],
    ]
    matcher.add("SKILLS", skill_patterns)

    # Education
    education_patterns = [
        [{"LOWER": {"IN": ["bachelor", "master", "phd", "degree", "diploma", "associate"]}}],
        [{"LOWER": "university"}],
        [{"LOWER": "college"}],
        [{"LOWER": "school"}]
    ]
    matcher.add("EDUCATION", education_patterns)

    # Experience
    experience_patterns = [
        [{"ENT_TYPE": "ORG"}],
        [{"LOWER": "experience"}],
        [{"LOWER": "worked"}],
        [{"LOWER": "internship"}],
        [{"ENT_TYPE": "DATE"}],
        [{"LOWER": "years"}],
    ]
    matcher.add("EXPERIENCE", experience_patterns)

    doc = nlp(text)
    matches = matcher(doc)

    entities = {"skills": set(), "education": set(), "experience": set()}

    for match_id, start, end in matches:
        span = doc[start:end]
        label = nlp.vocab.strings[match_id].lower()
        entities[label].add(span.text)
    
    # Convert sets to lists and return
    return {k: list(v) for k, v in entities.items()}

# Main parsing function - SINGLE DEFINITION
def parse_resume(file_path_or_text, file_type=None):
    """
    Parse resume from file path or raw text
    Args:
        file_path_or_text: Either file path (string) or raw text content
        file_type: 'pdf', 'docx', or None (if raw text is provided)
    Returns:
        dict: Contains 'skills', 'education', 'experience' keys
    """
    if file_type:
        # File path provided
        if file_type.lower() == "pdf":
            raw_text = extract_text_from_pdf(file_path_or_text)
        elif file_type.lower() == "docx":
            raw_text = extract_text_from_docx(file_path_or_text)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
    else:
        # Raw text provided
        raw_text = file_path_or_text

    cleaned_text = clean_and_standardize_text(raw_text)
    extracted_entities = extract_entities(cleaned_text)
    
    return extracted_entities

# Hard Match Logic
def calculate_similarity(skill_resume, skill_jd):
    """Calculate fuzzy similarity score between two skill strings."""
    return fuzz.token_set_ratio(skill_resume.lower(), skill_jd.lower())

def hard_match_score(resume_skills, must_have_skills, good_to_have_skills=None, threshold=80):
    """
    Compute a weighted hard match score between resume skills and JD skills.
    Args:
        resume_skills: list of skills extracted from resume
        must_have_skills: list of required skills with high priority
        good_to_have_skills: list of optional skills with lower priority (optional)
        threshold: similarity score threshold to consider a match valid
    Returns:
        float: score between 0 and 1
    """
    if good_to_have_skills is None:
        good_to_have_skills = []
        
    total_weight = 0
    weighted_score_sum = 0

    weights = {
        'must_have': 2,
        'good_to_have': 1
    }

    def best_match_score(skill, skill_list):
        best_score = 0
        for rs in skill_list:
            score = calculate_similarity(rs, skill)
            if score > best_score:
                best_score = score
        return best_score

    # Must-have skills
    for skill in must_have_skills:
        score = best_match_score(skill, resume_skills)
        if score >= threshold:
            weighted_score_sum += weights['must_have']
        total_weight += weights['must_have']

    # Good-to-have skills
    for skill in good_to_have_skills:
        score = best_match_score(skill, resume_skills)
        if score >= threshold:
            weighted_score_sum += weights['good_to_have']
        total_weight += weights['good_to_have']

    if total_weight == 0:
        return 0.0

    hard_score = weighted_score_sum / total_weight
    return hard_score

# Semantic Match Logic
def generate_embedding(text):
    """Generate embedding vector for given text using sentence-transformers."""
    if embedding_model is None:
        return None
    return embedding_model.encode(text, convert_to_tensor=True)

def cosine_similarity(embedding1, embedding2):
    """Compute cosine similarity between two embedding vectors."""
    if embedding1 is None or embedding2 is None:
        return 0.0
    return util.pytorch_cos_sim(embedding1, embedding2).item()

def semantic_match_score(resume_text, jd_text):
    """
    Generate embeddings for resume and JD, compute cosine similarity as semantic match score.
    Returns normalized score between 0 and 1.
    """
    if embedding_model is None:
        return 0.0
        
    emb_resume = generate_embedding(resume_text)
    emb_jd = generate_embedding(jd_text)
    cos_sim = cosine_similarity(emb_resume, emb_jd)
    normalized_score = (cos_sim + 1) / 2  # scale to 0-1
    return normalized_score

# Example usage
if __name__ == "__main__":
    import sys

    if len(sys.argv) != 3:
        print("Usage: python resume_parser.py <file_path> <file_type(pdf/docx)>")
        sys.exit(1)

    file_path = sys.argv[1]
    file_type = sys.argv[2]

    try:
        entities = parse_resume(file_path, file_type)
        print("\nExtracted Entities:")
        for k, v in entities.items():
            print(f"{k}: {v}")

        # Example scoring
        must_have_skills = ["Python", "Machine Learning", "SQL"]
        good_to_have_skills = ["Project Management", "AWS", "Docker"]
        resume_skills = entities.get("skills", [])

        hard_score = hard_match_score(resume_skills, must_have_skills, good_to_have_skills)
        print(f"\nHard Match Score: {hard_score:.2f}")
        
    except Exception as e:
        print(f"Error: {e}")
try:
    nlp = spacy.load("en_core_web_sm")
    print("✅ spaCy model loaded successfully.") 
except IOError:
    print("❌ spaCy model not found.") 
    nlp = None

try:
    embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
    print("✅ SentenceTransformer model loaded successfully.")
except Exception as e:
    print(f"❌ Error loading sentence transformer: {e}") # ADD THIS
    embedding_model = None