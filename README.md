# Automated Resume Relevance Check System 🚀

## Problem Statement

At Innomatics Research Labs, resume evaluation is a manual, time-consuming, and inconsistent process. Recruiters face delays in shortlisting candidates and high workloads, which affects the quality of the hiring process. This project aims to solve this by creating an **Automated Resume Relevance Check System** that evaluates resumes against job descriptions, providing a relevance score, a suitability verdict, and personalized feedback. This automation will ensure speed, consistency, and scalability, helping recruiters make data-driven decisions while reducing their manual effort.

---

## Approach

Our solution is an AI-powered resume evaluation engine that combines rule-based checks with LLM-based semantic understanding. The system is designed with a microservices-like architecture, separating the backend logic from the frontend interface for robustness and scalability. 

- **Frontend**: A **Streamlit** application provides the user interface. Recruiters can upload job descriptions (JDs) and resumes, view relevance scores, and see detailed feedback. Streamlit was chosen for its ability to quickly build an interactive, data-driven web application.
- **Backend**: A **FastAPI** service handles all the core business logic. It receives uploaded files from the frontend and manages the entire evaluation pipeline. This backend is designed to be asynchronous, ensuring it remains responsive even during computationally intensive tasks like resume parsing and LLM calls.
- **Parsing and Analysis**: We use libraries like **PyMuPDF** and **python-docx** to extract text from PDF and DOCX files. **spaCy** is utilized for named entity recognition (NER) and text normalization to prepare the data for analysis.
- **Scoring Mechanism**: The system employs a hybrid scoring model:
    1. **Hard Match**: A rule-based approach using keyword matching and fuzzy string matching to identify explicit skills and certifications.
    2. **Soft Match**: A semantic-based approach using **Sentence-Transformers** for generating embeddings of both the resume and JD. Cosine similarity is then used to determine the contextual relevance. We also leverage **LLM models (e.g., Gemini, GPT)** via **LangChain** for more nuanced reasoning and generating personalized feedback for students.
- **Database**: **SQLite** is used for local storage, saving evaluation results, scores, and feedback. This allows the placement team to access and filter past evaluations via a simple dashboard.

---

## Installation Steps

1.  **Clone the Repository**:
    ```bash
    git clone [https://github.com/your-username/automated-resume-checker.git](https://github.com/your-username/automated-resume-checker.git)
    cd automated-resume-checker
    ```

2.  **Create and Activate a Virtual Environment**:
    ```bash
    python -m venv venv
    # On macOS/Linux
    source venv/bin/activate
    # On Windows
    venv\Scripts\activate
    ```

3.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

4.  **Download necessary spaCy models**:
    ```bash
    python -m spacy download en_core_web_sm
    ```

5.  **Set up Environment Variables**:
    * Create a `.env` file in the project root.
    * Add your API keys for the LLM provider (e.g., OpenAI, Google Gemini).
    ```dotenv
    OPENAI_API_KEY="your_api_key_here"
    ```

---

## Usage

1.  **Start the FastAPI Backend**:
    * Navigate to the project root directory.
    * Run the uvicorn command to start the backend server.
    ```bash
    uvicorn main:app --reload
    ```
    The API will be available at `http://127.0.0.1:8000`.

2.  **Start the Streamlit Frontend**:
    * Open a **new terminal** and ensure your virtual environment is activated.
    * Navigate to the project root directory.
    * Run the Streamlit application.
    ```bash
    streamlit run app.py
    ```
    The Streamlit app will open automatically in your browser at `http://localhost:8501`.

Once both services are running, you can upload JDs and resumes via the Streamlit interface to begin the evaluation process.
