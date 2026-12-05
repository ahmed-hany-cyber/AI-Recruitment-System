import sqlite3
import json
import os

DATABASE_NAME = "database/candidates.db"


# ==========================================
# Database Connection
# ==========================================

def get_connection():
    os.makedirs("database", exist_ok=True)
    return sqlite3.connect(DATABASE_NAME)


# ==========================================
# Initialize Database
# ==========================================

def initialize_database():

    connection = get_connection()
    cursor = connection.cursor()

    # Candidates Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            file_name TEXT,
            score REAL,
            level TEXT,
            matched_skills TEXT,
            missing_skills TEXT,
            details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Check Existing Columns
    cursor.execute("PRAGMA table_info(candidates)")
    columns = [column[1] for column in cursor.fetchall()]

    if "file_hash" not in columns:
        cursor.execute("""
            ALTER TABLE candidates
            ADD COLUMN file_hash TEXT
        """)

    if "job_id" not in columns:
        cursor.execute("""
            ALTER TABLE candidates
            ADD COLUMN job_id INTEGER
        """)

    # Job Descriptions Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS job_descriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            required_skills TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    connection.commit()
    connection.close()


# ==========================================
# Duplicate CV Detection
# ==========================================

def is_duplicate_cv(file_hash, job_id=None):

    connection = get_connection()
    cursor = connection.cursor()

    if job_id is None:

        cursor.execute("""
            SELECT id, name, file_name, created_at
            FROM candidates
            WHERE file_hash = ?
            AND job_id IS NULL
            LIMIT 1
        """, (file_hash,))

    else:

        cursor.execute("""
            SELECT id, name, file_name, created_at
            FROM candidates
            WHERE file_hash = ?
            AND job_id = ?
            LIMIT 1
        """, (file_hash, job_id))

    result = cursor.fetchone()

    connection.close()

    if result:

        return {
            "is_duplicate": True,
            "candidate_id": result[0],
            "name": result[1],
            "file_name": result[2],
            "created_at": result[3]
        }

    return {
        "is_duplicate": False
    }


# ==========================================
# Save Candidate
# ==========================================

def save_candidate(candidate):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO candidates (
            name,
            file_name,
            score,
            level,
            matched_skills,
            missing_skills,
            details,
            file_hash,
            job_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        candidate["name"],
        candidate["file_name"],
        candidate["score"],
        candidate["level"],
        json.dumps(candidate["matched_skills"]),
        json.dumps(candidate["missing_skills"]),
        json.dumps(candidate["details"], ensure_ascii=False),
        candidate.get("file_hash"),
        candidate.get("job_id")
    ))

    connection.commit()
    connection.close()


# ==========================================
# Get All Candidates
# ==========================================

def get_all_candidates():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM candidates
        ORDER BY created_at DESC
    """)

    rows = cursor.fetchall()

    connection.close()

    candidates = []

    for row in rows:

        candidates.append({
            "id": row[0],
            "name": row[1],
            "file_name": row[2],
            "score": row[3],
            "level": row[4],
            "matched_skills": json.loads(row[5] or "[]"),
            "missing_skills": json.loads(row[6] or "[]"),
            "details": json.loads(row[7] or "{}"),
            "created_at": row[8],
            "file_hash": row[9] if len(row) > 9 else None,
            "job_id": row[10] if len(row) > 10 else None
        })

    return candidates


# ==========================================
# Get Candidate By ID
# ==========================================

def get_candidate_by_id(candidate_id):

    candidates = get_all_candidates()

    for candidate in candidates:

        if candidate["id"] == candidate_id:
            return candidate

    return None


# ==========================================
# Get Candidates By Job
# ==========================================

def get_candidates_by_job(job_id):

    candidates = get_all_candidates()

    job_candidates = [
        candidate
        for candidate in candidates
        if candidate.get("job_id") == job_id
    ]

    job_candidates.sort(
        key=lambda candidate: candidate.get("score") or 0,
        reverse=True
    )

    return job_candidates


# ==========================================
# Delete Candidate
# ==========================================

def delete_candidate(candidate_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM candidates
        WHERE id = ?
    """, (candidate_id,))

    connection.commit()
    connection.close()


# ==========================================
# Save Job Description
# ==========================================

def save_job_description(title, description, required_skills=None):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO job_descriptions (
            title,
            description,
            required_skills
        )
        VALUES (?, ?, ?)
    """, (
        title,
        description,
        json.dumps(required_skills or [], ensure_ascii=False)
    ))

    job_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return job_id


# ==========================================
# Get All Job Descriptions
# ==========================================

def get_all_job_descriptions():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, title, description, required_skills, created_at
        FROM job_descriptions
        ORDER BY created_at DESC
    """)

    rows = cursor.fetchall()

    connection.close()

    jobs = []

    for row in rows:

        jobs.append({
            "id": row[0],
            "title": row[1],
            "description": row[2],
            "required_skills": json.loads(row[3] or "[]"),
            "created_at": row[4]
        })

    return jobs


# ==========================================
# Update Job Description
# ==========================================

def update_job_description(
    job_id,
    title,
    description,
    required_skills=None
):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE job_descriptions
        SET title = ?,
            description = ?,
            required_skills = ?
        WHERE id = ?
    """, (
        title,
        description,
        json.dumps(required_skills or [], ensure_ascii=False),
        job_id
    ))

    connection.commit()
    connection.close()


# ==========================================
# Delete Job Description
# ==========================================

def delete_job_description(job_id):

    connection = get_connection()
    cursor = connection.cursor()

    # Remove job association from candidates
    cursor.execute("""
        UPDATE candidates
        SET job_id = NULL
        WHERE job_id = ?
    """, (job_id,))

    cursor.execute("""
        DELETE FROM job_descriptions
        WHERE id = ?
    """, (job_id,))

    connection.commit()
    connection.close()