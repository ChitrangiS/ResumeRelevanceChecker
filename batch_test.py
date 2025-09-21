import os
from resume_parser import parse_resume  # Import your parser function

def get_file_type(filename):
    ext = filename.split('.')[-1].lower()
    if ext == 'pdf':
        return 'pdf'
    elif ext == 'docx':
        return 'docx'
    else:
        return None

def batch_process_resumes(folder_path):
    results = {}
    for filename in os.listdir(folder_path):
        file_path = os.path.join(folder_path, filename)
        file_type = get_file_type(filename)
        if file_type is None:
            print(f"Skipping unsupported file: {filename}")
            continue
        try:
            print(f"Processing {filename} ...")
            entities = parse_resume(file_path, file_type)
            results[filename] = entities
        except Exception as e:
            print(f"Error processing {filename}: {e}")
    return results

if __name__ == "__main__":
    dataset_folder = r"C:\Users\samal\OneDrive\Desktop\Automated Resume Relevance Check System\dataset\Resumes"

    all_results = batch_process_resumes(dataset_folder) 
    for file, entities in all_results.items():
        print(f"\nFile: {file}")
        for entity_type, values in entities.items():
            print(f"  {entity_type}: {values}")
