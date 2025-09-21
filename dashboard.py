import streamlit as st
import requests
import pandas as pd
import time

# ---------------------------
# Configuration - set your backend API base URL here
API_BASE_URL = "http://127.0.0.1:8000"  # Back to port 8000

# ---------------------------
# Helper functions to interact with backend API

def upload_jd(file):
    """Uploads a Job Description file to backend and returns jd_id."""
    try:
        files = {"file": (file.name, file, file.type)}
        response = requests.post(f"{API_BASE_URL}/upload_jd", files=files, timeout=30)
        if response.status_code == 200:
            return response.json().get("jd_id")
        else:
            st.error(f"Failed to upload JD: {response.text}")
            return None
    except requests.exceptions.RequestException as e:
        st.error(f"Connection error: {e}")
        return None

def upload_resume(file):
    """Uploads a resume file to backend and returns resume_id."""
    try:
        files = {"file": (file.name, file, file.type)}
        response = requests.post(f"{API_BASE_URL}/upload_resume", files=files, timeout=30)
        if response.status_code == 200:
            return response.json().get("resume_id")
        else:
            st.error(f"Failed to upload resume {file.name}: {response.text}")
            return None
    except requests.exceptions.RequestException as e:
        st.error(f"Connection error uploading {file.name}: {e}")
        return None

def trigger_evaluation(jd_id, resume_id):
    """Starts evaluation for a given JD and resume, returns evaluation_id."""
    try:
        data = {"jd_id": jd_id, "resume_id": resume_id}
        response = requests.post(f"{API_BASE_URL}/evaluate", data=data, timeout=30)
        if response.status_code == 200:
            return response.json().get("evaluation_id")
        else:
            st.error(f"Failed to trigger evaluation: {response.text}")
            return None
    except requests.exceptions.RequestException as e:
        st.error(f"Connection error during evaluation: {e}")
        return None

def fetch_evaluation_results(eval_id):
    """Fetch evaluation results by evaluation_id."""
    try:
        response = requests.get(f"{API_BASE_URL}/evaluation_results/{eval_id}", timeout=30)
        if response.status_code == 200:
            return response.json()
        else:
            return None
    except requests.exceptions.RequestException as e:
        st.error(f"Connection error fetching results: {e}")
        return None

def check_api_connection():
    """Check if the API is running."""
    try:
        response = requests.get(f"{API_BASE_URL}/", timeout=5)
        return response.status_code == 200
    except:
        return False

# ---------------------------
# Streamlit App UI

st.title("Placement Team Dashboard")

st.markdown("""
Upload a Job Description (JD) and multiple candidate resumes.
The system will parse, evaluate relevance, and display scoring results.
""")

# Check API connection
if not check_api_connection():
    st.error(f"❌ Cannot connect to the backend API at {API_BASE_URL}")
    st.info("Make sure the FastAPI server is running with: `python main.py`")
    st.stop()
else:
    st.success(f"✅ Connected to backend API at {API_BASE_URL}")

# Upload JD file section
st.header("Step 1: Upload Job Description")
jd_file = st.file_uploader("Upload Job Description (PDF/DOCX)", type=["pdf", "docx"])

if jd_file:
    if st.button("Upload JD and Start Processing"):
        with st.spinner("Uploading and processing JD..."):
            jd_id = upload_jd(jd_file)
            if jd_id:
                st.success(f"JD uploaded successfully. JD ID: {jd_id}")
                st.session_state["jd_id"] = jd_id
                st.session_state["jd_filename"] = jd_file.name

# Show current JD status
if "jd_id" in st.session_state:
    st.info(f"✅ Current JD: {st.session_state.get('jd_filename', 'Unknown')} (ID: {st.session_state['jd_id']})")

# Upload multiple resumes section
st.header("Step 2: Upload Candidate Resumes")
resume_files = st.file_uploader(
    "Upload Candidate Resumes (PDF/DOCX) - You can select multiple files",
    type=["pdf", "docx"],
    accept_multiple_files=True)

# Initialize session states to keep track of IDs and results
if "resume_ids" not in st.session_state:
    st.session_state["resume_ids"] = []
if "evaluation_ids" not in st.session_state:
    st.session_state["evaluation_ids"] = []
if "evaluation_results" not in st.session_state:
    st.session_state["evaluation_results"] = {}
if "resume_filenames" not in st.session_state:
    st.session_state["resume_filenames"] = {}

# Upload resumes and trigger evaluation
if resume_files and "jd_id" in st.session_state:
    if st.button("Upload Resumes and Start Evaluation"):
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        total_files = len(resume_files)
        successful_uploads = 0
        
        # Clear previous results
        st.session_state["resume_ids"] = []
        st.session_state["evaluation_ids"] = []
        st.session_state["evaluation_results"] = {}
        st.session_state["resume_filenames"] = {}
        
        for i, file in enumerate(resume_files):
            status_text.text(f"Processing {file.name}...")
            
            resume_id = upload_resume(file)
            if resume_id:
                st.session_state["resume_ids"].append(resume_id)
                st.session_state["resume_filenames"][resume_id] = file.name
                
                eval_id = trigger_evaluation(st.session_state["jd_id"], resume_id)
                if eval_id:
                    st.session_state["evaluation_ids"].append(eval_id)
                    successful_uploads += 1
            
            progress_bar.progress((i + 1) / total_files)
        
        status_text.text("Processing complete!")
        st.success(f"Successfully processed {successful_uploads}/{total_files} resumes!")

# Display evaluation results table
st.header("Step 3: Evaluation Results")

if st.session_state.get("evaluation_ids"):
    # Auto-refresh button
    if st.button("🔄 Refresh Results"):
        st.session_state["evaluation_results"] = {}  # Clear cache to force refresh
    
    # Fetch and cache results if not already fetched
    incomplete_evaluations = 0
    for eval_id in st.session_state["evaluation_ids"]:
        if eval_id not in st.session_state["evaluation_results"]:
            result = fetch_evaluation_results(eval_id)
            if result:
                if result.get("status") == "completed":
                    st.session_state["evaluation_results"][eval_id] = result
                else:
                    incomplete_evaluations += 1

    # Show status
    if incomplete_evaluations > 0:
        st.info(f"⏳ {incomplete_evaluations} evaluations still in progress. Results will appear automatically.")
        time.sleep(2)  # Auto refresh every 2 seconds
        st.rerun()

    results_list = list(st.session_state["evaluation_results"].values())

    if results_list:
        # Add resume filenames to results
        for result in results_list:
            resume_id = result.get("resume_id")
            result["resume_filename"] = st.session_state["resume_filenames"].get(resume_id, "Unknown")

        # Prepare dataframe for summary display
        df = pd.DataFrame(results_list)
        
        # Create display dataframe with relevant columns
        display_columns = ["resume_filename", "final_score", "verdict", "evaluation_id"]
        df_display = df[display_columns].copy()
        df_display = df_display.rename(columns={
            "resume_filename": "Resume File", 
            "final_score": "Relevance Score", 
            "verdict": "Verdict",
            "evaluation_id": "Evaluation ID"
        })
        
        # Format scores
        df_display["Relevance Score"] = df_display["Relevance Score"].apply(
            lambda x: f"{x:.2f}" if pd.notnull(x) else "N/A"
        )

        # Sort by relevance score (descending)
        df_display_sorted = df_display.sort_values("Relevance Score", ascending=False)

        st.subheader("📊 Summary Results")
        st.dataframe(df_display_sorted, use_container_width=True)

        # Show details for selected evaluation
        st.subheader("🔍 Detailed Evaluation")
        selected_eval = st.selectbox(
            "Select an evaluation to view full details", 
            df_display_sorted["Evaluation ID"].tolist(),
            format_func=lambda x: f"{st.session_state['resume_filenames'].get(next(res['resume_id'] for res in results_list if res['evaluation_id'] == x), 'Unknown')} - {x[:8]}..."
        )

        selected_result = next((res for res in results_list if res["evaluation_id"] == selected_eval), None)
        if selected_result:
            col1, col2 = st.columns(2)
            
            with col1:
                st.metric("Overall Relevance Score", f"{selected_result.get('final_score', 0):.2f}")
                st.metric("Hard Match Score", f"{selected_result.get('hard_score', 0):.2f}")
                st.metric("Semantic Match Score", f"{selected_result.get('semantic_score', 0):.2f}")
            
            with col2:
                verdict = selected_result.get('verdict', 'Unknown')
                verdict_color = {"High": "🟢", "Medium": "🟡", "Low": "🔴"}.get(verdict, "⚪")
                st.metric("Verdict", f"{verdict_color} {verdict}")
            
            st.write("### 🚫 Missing Skills")
            missing_skills = selected_result.get("missing_skills", "None")
            if missing_skills and missing_skills.lower() != "none":
                st.error(f"❌ {missing_skills}")
            else:
                st.success("✅ All required skills found!")
            
            st.write("### 💡 Improvement Suggestions")
            suggestions = selected_result.get("suggestions", "None")
            if suggestions and suggestions.lower() != "none":
                st.info(f"💭 {suggestions}")
            else:
                st.success("✅ No specific suggestions - good match!")
    else:
        st.info("⏳ Evaluation results are being processed. Please wait or refresh the page.")
else:
    st.info("📝 Upload a JD and resumes above to see evaluation results here.")

# Footer
st.markdown("---")
st.markdown("**Resume Relevance Check System** - Automated candidate screening powered by AI")