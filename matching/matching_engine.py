import re


# ==========================================
# Skills Supported by the Matching Engine
# ==========================================

SKILLS = [
    "Python",
    "Java",
    "C++",
    "OOP",
    "SQL",
    "MySQL",
    "SQLite",
    "REST APIs",
    "Git",
    "GitHub",
    "Docker",
    "Linux",
    "HTML",
    "CSS",
    "JavaScript",
    "Machine Learning",
    "Data Analysis",
    "Networking",
    "Cybersecurity"
]


# ==========================================
# Skill Aliases
# ==========================================

SKILL_ALIASES = {

    "Python": [
        "python",
        "python programming"
    ],

    "Java": [
        "java",
        "java programming"
    ],

    "C++": [
        "c++",
        "cpp"
    ],

    "OOP": [
        "oop",
        "object oriented programming",
        "object-oriented programming",
        "object oriented programming oop"
    ],

    "SQL": [
        "sql",
        "structured query language",
        "relational databases"
    ],

    "MySQL": [
        "mysql",
        "mysql database"
    ],

    "SQLite": [
        "sqlite",
        "sqlite database"
    ],

    "REST APIs": [
        "rest api",
        "rest apis",
        "restful api",
        "restful apis",
        "rest api fundamentals"
    ],

    "Git": [
        "git",
        "version control"
    ],

    "GitHub": [
        "github"
    ],

    "Docker": [
        "docker",
        "containerization"
    ],

    "Linux": [
        "linux",
        "linux operating system"
    ],

    "HTML": [
        "html",
        "hypertext markup language"
    ],

    "CSS": [
        "css",
        "cascading style sheets"
    ],

    "JavaScript": [
        "javascript",
        "js"
    ],

    "Machine Learning": [
        "machine learning",
        "ml"
    ],

    "Data Analysis": [
        "data analysis",
        "data analytics"
    ],

    "Networking": [
        "networking",
        "computer networking",
        "computer networks"
    ],

    "Cybersecurity": [
        "cybersecurity",
        "cyber security",
        "information security",
        "infosec"
    ]
}


# ==========================================
# Normalize Text
# ==========================================

def normalize_text(text):

    if not isinstance(text, str):
        return ""

    text = text.lower()

    text = text.replace("-", " ")

    text = " ".join(text.split())

    return text


# ==========================================
# Check if Skill Exists in Text
# ==========================================

def skill_exists(skill, text):

    # Normalize the text before searching
    text = normalize_text(text)

    aliases = SKILL_ALIASES.get(skill, [skill])

    for alias in aliases:

        normalized_alias = normalize_text(alias)

        pattern = (
            r"(?<!\w)"
            + re.escape(normalized_alias)
            + r"(?!\w)"
        )

        if re.search(pattern, text):

            return True

    return False


# ==========================================
# Extract Required Skills from Job Description
# ==========================================

def extract_required_skills(job_description):

    text = normalize_text(job_description)

    found_skills = []

    for skill in SKILLS:

        if skill_exists(skill, text):

            found_skills.append(skill)

    return found_skills


# ==========================================
# Calculate Candidate Match
# ==========================================

def calculate_match(candidate_skills, required_skills):

    # Combine candidate skills into one text

    candidate_text = " ".join(
        normalize_text(skill)
        for skill in candidate_skills
        if isinstance(skill, str)
    )

    matched_skills = []
    missing_skills = []

    # Check every required skill

    for skill in required_skills:

        if skill_exists(skill, candidate_text):

            matched_skills.append(skill)

        else:

            missing_skills.append(skill)

    # Calculate Match Score

    total_skills = len(required_skills)

    if total_skills > 0:

        score = (
            len(matched_skills) / total_skills
        ) * 100

    else:

        score = 0

    return {

        "match_score": round(score, 2),

        "matched_skills": matched_skills,

        "missing_skills": missing_skills,

        "total_required_skills": total_skills

    }