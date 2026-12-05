import ollama
import json


MODEL_NAME = "qwen2.5:7b"


def analyze_cv(cv_text, job_description=""):
    
    prompt = f"""
    You are an expert AI recruitment assistant.

    Analyze the following candidate CV.

    Extract the following information:

    1. Full name
    2. Email
    3. Phone
    4. Job title
    5. Professional summary
    6. Technical skills
    7. Soft skills
    8. Education
    9. Work experience
    10. Projects
    11. Certifications
    12. Languages

    Rules:
    - Extract information only from the CV.
    - Do not invent missing information.
    - Use null for missing personal information.
    - Do not assume a skill based only on a job title.
    - Return valid JSON only.

    JOB DESCRIPTION:
    {job_description}

    CANDIDATE CV:
    {cv_text}

    Return JSON using this structure:

    {{
        "full_name": null,
        "email": null,
        "phone": null,
        "job_title": null,
        "professional_summary": null,
        "technical_skills": [],
        "soft_skills": [],
        "education": [],
        "experience": [],
        "projects": [],
        "certifications": [],
        "languages": []
    }}
    """

    try:

        response = ollama.chat(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            format="json",
            options={
                "temperature": 0
            }
        )

        result = json.loads(
            response["message"]["content"]
        )

        return result

    except Exception as e:

        print(f"AI Analysis Error: {e}")

        return None