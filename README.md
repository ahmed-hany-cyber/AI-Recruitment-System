# AI Recruitment System

An intelligent recruitment system designed to analyze CVs, extract candidate information, evaluate technical skills, and help recruiters identify suitable candidates for job positions.

## Features

- Upload CVs in PDF and DOCX formats.
- Extract candidate information using AI.
- Analyze CVs using a local AI model.
- Extract technical and soft skills.
- Match candidate skills with job requirements.
- Calculate candidate match scores.
- Detect duplicate CVs.
- Store candidate information using SQLite.
- Manage multiple job descriptions.
- Rank candidates for each job.
- Compare candidates.
- Generate detailed PDF reports.
- Export candidate data to CSV and JSON.

## Technologies Used

- Python
- Streamlit
- Ollama
- Qwen 2.5 (7B)
- SQLite
- Pandas
- Scikit-learn
- PyMuPDF
- python-docx
- ReportLab

## Project Structure

```text
Ai/
├── ai/
├── database/
├── matching/
├── parser/
├── reports/
├── screenshots/
├── data/
├── app.py
└── README.md
```

---

---

## 📸 Application Screenshots

### 1. Main Dashboard

![AI Recruitment System Dashboard](screenshots/dashboard.png)

### 2. Candidates Dashboard

![Candidates Dashboard](screenshots/candidates_dashboard.png)

### 3. Job Management

![Job Management](screenshots/job_management.png)

### 4. PDF Report Preview

![PDF Report Preview](screenshots/pdf_report_preview.png)