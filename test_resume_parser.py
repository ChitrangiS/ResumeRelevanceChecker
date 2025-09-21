from resume_parser import parse_resume

def test_parser():
    file_path = "resume - 1.pdf"

    file_type = "pdf"
    try:
        text, entities = parse_resume(file_path, file_type)
        print("Parsed Text Snippet:", text[:200])
        print("Extracted Entities:", entities)
    except Exception as e:
        print("Error during parsing:", e)

if __name__ == "__main__":
    test_parser()