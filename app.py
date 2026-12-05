import streamlit as st
import pandas as pd
import json
import hashlib

from parser.pdf_parser import extract_text_from_pdf
from parser.docx_parser import extract_text_from_docx

from database.db_manager import (
    initialize_database,
    save_candidate,
    get_all_candidates,
    get_candidates_by_job,
    delete_candidate,
    is_duplicate_cv,
    save_job_description,
    get_all_job_descriptions,
    update_job_description,
    delete_job_description
)

from ai.cv_analyzer import analyze_cv

from matching.matching_engine import (
    SKILLS,
    extract_required_skills,
    calculate_match,
    skill_exists
)

from reports.pdf_report import create_candidate_pdf


# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="AI Recruitment System",
    page_icon="📄",
    layout="wide"
)


# ==========================================
# INITIALIZE DATABASE
# ==========================================

initialize_database()


# ==========================================
# SESSION STATE
# ==========================================

if "candidates" not in st.session_state:
    st.session_state.candidates = []

if "analysis_completed" not in st.session_state:
    st.session_state.analysis_completed = False


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def get_candidate_level(score):

    if score >= 70:
        return "High"

    elif score >= 40:
        return "Medium"

    return "Low"


def format_comparison_value(value):

    if value is None:
        return "Not available"

    if isinstance(value, list):

        if not value:
            return "Not available"

        formatted_items = []

        for item in value:

            if isinstance(item, dict):
                formatted_items.append(
                    json.dumps(item, ensure_ascii=False)
                )

            else:
                formatted_items.append(str(item))

        return "\n".join(
            f"• {item}" for item in formatted_items
        )

    if isinstance(value, dict):

        return json.dumps(
            value,
            ensure_ascii=False,
            indent=2
        )

    value = str(value).strip()

    return value if value else "Not available"


def generate_file_hash(file):

    file_content = file.getvalue()

    return hashlib.sha256(file_content).hexdigest()


# ==========================================
# GET CANDIDATE EXPERIENCE STATUS
# ==========================================

def get_experience_status(candidate):

    details = candidate.get("details") or {}

    if not isinstance(details, dict):
        return "Unknown"

    experience = details.get("experience", [])

    if not isinstance(experience, list):
        return "Unknown"

    if not experience:
        return "No Experience Listed"

    entry_level_keywords = [
        "entry-level",
        "entry level",
        "recent graduate",
        "fresh graduate",
        "no full-time professional experience",
        "no professional experience",
        "no work experience"
    ]

    has_experience = False

    for item in experience:

        if isinstance(item, dict):

            role = str(item.get("role") or "")

            description = str(
                item.get("description") or ""
            )

            experience_text = (
                role + " " + description
            ).lower()

        else:

            experience_text = str(item).lower()

        if not experience_text.strip():
            continue

        if any(
            keyword in experience_text
            for keyword in entry_level_keywords
        ):
            return "Entry Level"

        has_experience = True

    if has_experience:
        return "Experienced"

    return "No Experience Listed"


# ==========================================
# RESOLVE CANDIDATE JOB TITLE
# ==========================================

def resolve_candidate_job_title(candidate, job_title=None):

    # Priority 1: Job title passed directly
    if job_title:
        return job_title

    # Priority 2: Job title already stored in candidate
    if candidate.get("job_title"):
        return candidate["job_title"]

    details = candidate.get("details") or {}

    if isinstance(details, dict):

        if details.get("job_title"):
            return details["job_title"]

    # Priority 3: Find job using candidate job_id
    candidate_job_id = candidate.get("job_id")

    if candidate_job_id is not None:

        saved_jobs = get_all_job_descriptions()

        for job in saved_jobs:

            if str(job["id"]) == str(candidate_job_id):

                return job["title"]

    return "Manual Job Description"


# ==========================================
# DISPLAY CANDIDATE REPORT
# ==========================================

def display_candidate_report(candidate, rank=None, job_title=None):

    if rank is not None:
        title = f"#{rank} - {candidate['name']}"

    else:
        title = candidate["name"]

    with st.expander(
        f"{title} ({candidate['score']:.2f}%)"
    ):

        st.write(
            f"**Original File:** {candidate['file_name']}"
        )

        st.write(
            f"**Evaluation Level:** {candidate['level']}"
        )

        st.metric(
            "Match Score",
            f"{candidate['score']:.2f}%"
        )

        st.progress(
            max(
                0.0,
                min(1.0, candidate["score"] / 100)
            )
        )

        st.subheader("✅ Matched Skills")

        if candidate["matched_skills"]:

            for skill in candidate["matched_skills"]:
                st.success(skill)

        else:
            st.info("No matching skills found.")

        st.subheader("❌ Missing Skills")

        if candidate["missing_skills"]:

            for skill in candidate["missing_skills"]:
                st.error(skill)

        else:
            st.success("No missing skills!")

        st.subheader("Candidate Information")

        st.json(candidate["details"])

        # ==================================
        # JSON REPORT
        # ==================================

        report = {

            "rank": rank,

            "candidate_id": candidate.get("id"),

            "candidate_name": candidate["name"],

            "file_name": candidate["file_name"],

            "match_score": candidate["score"],

            "match_level": candidate["level"],

            "matched_skills": candidate["matched_skills"],

            "missing_skills": candidate["missing_skills"],

            "candidate_information": candidate["details"]

        }

        report_json = json.dumps(
            report,
            ensure_ascii=False,
            indent=4
        )

        st.download_button(
            label="📥 Download JSON Report",
            data=report_json,
            file_name=f"candidate_{candidate.get('id', rank or 0)}_report.json",
            mime="application/json",
            key=f"download_json_{candidate.get('id', rank or candidate['file_name'])}"
        )

        # ==================================
        # PDF REPORT WITH JOB TITLE
        # ==================================

        try:

            pdf_candidate = dict(candidate)

            pdf_details = dict(
                candidate.get("details") or {}
            )

            # Resolve the correct job title
            resolved_job_title = resolve_candidate_job_title(
                candidate,
                job_title
            )

            # Add job title to PDF data
            pdf_candidate["job_title"] = resolved_job_title

            pdf_details["job_title"] = resolved_job_title

            pdf_candidate["details"] = pdf_details

            # Generate PDF
            pdf_data = create_candidate_pdf(
                pdf_candidate
            )

            st.download_button(
                label="📄 Download PDF Report",
                data=pdf_data,
                file_name=f"candidate_{candidate.get('id', rank or 0)}_report.pdf",
                mime="application/pdf",
                key=f"download_pdf_{candidate.get('id', rank or candidate['file_name'])}"
            )

        except Exception as error:

            st.error(
                f"Could not generate PDF report: {error}"
            )


# ==========================================
# ADVANCED FILTER CANDIDATES
# ==========================================

def filter_candidates(
    candidates,
    search_name="",
    selected_level="All",
    min_score=0,
    required_skills=None,
    selected_experience="All"
):

    if required_skills is None:
        required_skills = []

    filtered = []

    for candidate in candidates:

        name = str(candidate.get("name") or "")

        name_match = (
            search_name.lower() in name.lower()
        )

        level_match = (
            selected_level == "All"
            or candidate.get("level") == selected_level
        )

        score = candidate.get("score", 0) or 0

        score_match = score >= min_score

        details = candidate.get("details") or {}

        if not isinstance(details, dict):
            details = {}

        candidate_skills = details.get(
            "technical_skills", []
        )

        if isinstance(candidate_skills, str):
            candidate_skills = [candidate_skills]

        if not isinstance(candidate_skills, list):
            candidate_skills = []

        candidate_skills_text = " ".join(
            str(skill)
            for skill in candidate_skills
        )

        skills_match = all(
            skill_exists(skill, candidate_skills_text)
            for skill in required_skills
        )

        experience_status = get_experience_status(
            candidate
        )

        experience_match = (
            selected_experience == "All"
            or experience_status == selected_experience
        )

        if (
            name_match
            and level_match
            and score_match
            and skills_match
            and experience_match
        ):

            filtered.append(candidate)

    return filtered


# ==========================================
# SIDEBAR NAVIGATION
# ==========================================

st.sidebar.title("🤖 AI Recruitment System")

page = st.sidebar.radio(
    "Navigation",
    [
        "CV Analysis",
        "Saved Candidates",
        "Dashboard",
        "Compare Candidates",
        "Job Management"
    ]
)


# ==========================================
# MAIN TITLE
# ==========================================

st.title("🤖 AI Recruitment System")

st.subheader("Intelligent Resume Screening & Ranking")

st.write(
    "Analyze, compare and rank candidates using Artificial Intelligence."
)


# ==========================================
# PAGE 1: CV ANALYSIS
# ==========================================

if page == "CV Analysis":

    st.header("📋 Job Description")

    saved_jobs = get_all_job_descriptions()

    job_id = None
    job_description = ""
    required_skills = []

    # ==========================================
    # CHOOSE JOB DESCRIPTION SOURCE
    # ==========================================

    if saved_jobs:

        job_mode = st.radio(
            "Choose Job Description Source",
            [
                "Select Saved Job",
                "Enter Manually"
            ],
            horizontal=True,
            key="job_description_mode"
        )

    else:

        st.info(
            "No saved jobs found. You can enter a Job Description "
            "manually or create a saved job from Job Management."
        )

        job_mode = "Enter Manually"

    # ==========================================
    # SELECT SAVED JOB
    # ==========================================

    if job_mode == "Select Saved Job":

        selected_job = st.selectbox(
            "Select a Saved Job",
            options=saved_jobs,
            format_func=lambda job: (
                f"{job['title']} (ID: {job['id']})"
            ),
            key="selected_saved_job"
        )

        if selected_job:

            job_id = selected_job["id"]

            job_description = selected_job["description"]

            st.success(
                f"Selected Job: {selected_job['title']}"
            )

            st.text_area(
                "Job Description",
                value=job_description,
                height=200,
                disabled=True,
                key="saved_job_description"
            )

            required_skills = extract_required_skills(
                job_description
            )

    # ==========================================
    # ENTER MANUALLY
    # ==========================================

    else:

        job_description = st.text_area(
            "Enter Job Requirements",
            placeholder="Enter required skills and experience...",
            height=200,
            key="manual_job_description"
        )

        required_skills = extract_required_skills(
            job_description
        )

    # ==========================================
    # DISPLAY REQUIRED SKILLS
    # ==========================================

    if required_skills:

        st.write("**Required Skills:**")

        st.write(", ".join(required_skills))

    else:

        st.warning(
            "No supported skills detected in this Job Description."
        )

    st.divider()

    # ==========================================
    # UPLOAD CANDIDATES CVs
    # ==========================================

    st.header("📂 Upload Candidates CVs")

    uploaded_files = st.file_uploader(
        "Upload PDF or DOCX files",
        type=["pdf", "docx"],
        accept_multiple_files=True
    )

    if st.button(
        "🚀 Analyze Candidates",
        use_container_width=True
    ):

        if not uploaded_files:

            st.warning("Please upload CV files.")

        elif not job_description.strip():

            st.warning("Please enter a Job Description.")

        elif not required_skills:

            st.warning(
                "No supported skills found in Job Description."
            )

        else:

            st.session_state.candidates = []

            st.session_state.analysis_completed = False

            progress_bar = st.progress(0)

            status_text = st.empty()

            total_files = len(uploaded_files)

            successful_candidates = 0

            duplicate_count = 0

            for index, file in enumerate(uploaded_files):

                status_text.write(
                    f"Processing {file.name}..."
                )

                try:

                    # ==================================
                    # GENERATE FILE HASH
                    # ==================================

                    file_hash = generate_file_hash(file)

                    # ==================================
                    # CHECK DUPLICATE FOR THIS JOB
                    # ==================================

                    duplicate_result = is_duplicate_cv(
                        file_hash,
                        job_id
                    )

                    if duplicate_result["is_duplicate"]:

                        duplicate_count += 1

                        st.warning(
                            f"⚠️ Duplicate CV Skipped!\n\n"
                            f"File: {file.name}\n\n"
                            f"Previously uploaded as: "
                            f"{duplicate_result['file_name']}\n\n"
                            f"Candidate: "
                            f"{duplicate_result['name']}\n\n"
                            f"Previous Upload Date: "
                            f"{duplicate_result['created_at']}\n\n"
                            f"This CV will not be analyzed or saved again "
                            f"for this job."
                        )

                        continue

                    # ==================================
                    # EXTRACT TEXT
                    # ==================================

                    file.seek(0)

                    if file.name.lower().endswith(".pdf"):

                        text = extract_text_from_pdf(file)

                    else:

                        text = extract_text_from_docx(file)

                    if not text.strip():

                        st.warning(
                            f"No readable text found in {file.name}"
                        )

                        continue

                    # ==================================
                    # AI ANALYSIS
                    # ==================================

                    result = analyze_cv(
                        text,
                        job_description
                    )

                    if not result:

                        st.error(
                            f"AI analysis failed for {file.name}"
                        )

                        continue

                    # ==================================
                    # EXTRACT CANDIDATE SKILLS
                    # ==================================

                    candidate_skills = result.get(
                        "technical_skills", []
                    )

                    if isinstance(candidate_skills, str):
                        candidate_skills = [candidate_skills]

                    if not isinstance(candidate_skills, list):
                        candidate_skills = []

                    # ==================================
                    # CALCULATE MATCHING SCORE
                    # ==================================

                    match_result = calculate_match(
                        candidate_skills,
                        required_skills
                    )

                    candidate_name = (
                        result.get("full_name")
                        or file.name
                    )

                    score = float(
                        match_result["match_score"]
                    )

                    level = get_candidate_level(score)

                    # ==================================
                    # CREATE CANDIDATE
                    # ==================================

                    candidate = {

                        "name": candidate_name,

                        "file_name": file.name,

                        "score": score,

                        "level": level,

                        "matched_skills": match_result["matched_skills"],

                        "missing_skills": match_result["missing_skills"],

                        "details": result,

                        "file_hash": file_hash,

                        "job_id": job_id

                    }

                    # ==================================
                    # SAVE CANDIDATE
                    # ==================================

                    save_candidate(candidate)

                    st.session_state.candidates.append(
                        candidate
                    )

                    successful_candidates += 1

                except Exception as error:

                    st.error(
                        f"Error processing {file.name}: {error}"
                    )

                finally:

                    progress_bar.progress(
                        (index + 1) / total_files
                    )

            # ==========================================
            # ANALYSIS COMPLETED
            # ==========================================

            status_text.success(
                f"Processing Completed! "
                f"Successfully analyzed {successful_candidates} "
                f"of {total_files} CVs."
            )

            if duplicate_count > 0:

                st.warning(
                    f"⚠️ {duplicate_count} duplicate CV(s) were skipped. "
                    f"They were not analyzed or saved again."
                )

            st.session_state.analysis_completed = True

    # ==========================================
    # DISPLAY ANALYSIS RESULTS
    # ==========================================

    if st.session_state.analysis_completed:

        candidates = st.session_state.candidates

        st.divider()

        st.header("📊 Candidates Dashboard")

        if candidates:

            sorted_candidates = sorted(
                candidates,
                key=lambda candidate: candidate["score"],
                reverse=True
            )

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Total New Candidates",
                len(sorted_candidates)
            )

            average_score = sum(
                candidate["score"]
                for candidate in sorted_candidates
            ) / len(sorted_candidates)

            col2.metric(
                "Average Match Score",
                f"{average_score:.2f}%"
            )

            col3.metric(
                "Highest Match Score",
                f"{sorted_candidates[0]['score']:.2f}%"
            )

            st.divider()

            st.subheader("🔎 Search & Filter Candidates")

            col1, col2 = st.columns(2)

            with col1:

                search_name = st.text_input(
                    "Search by Candidate Name",
                    key="current_search"
                )

            with col2:

                selected_level = st.selectbox(
                    "Filter by Match Level",
                    ["All", "High", "Medium", "Low"],
                    key="current_level"
                )

            filtered_candidates = filter_candidates(
                sorted_candidates,
                search_name,
                selected_level
            )

            st.write(
                f"Showing {len(filtered_candidates)} "
                f"of {len(sorted_candidates)} candidates."
            )

            st.subheader("🏆 Candidate Ranking")

            if filtered_candidates:

                table_data = []

                for rank, candidate in enumerate(
                    filtered_candidates,
                    start=1
                ):

                    table_data.append({

                        "Rank": rank,

                        "Candidate": candidate["name"],

                        "Match Score": f"{candidate['score']:.2f}%",

                        "Match Level": candidate["level"],

                        "Matched Skills": len(
                            candidate["matched_skills"]
                        ),

                        "Missing Skills": len(
                            candidate["missing_skills"]
                        )

                    })

                df = pd.DataFrame(table_data)

                st.dataframe(
                    df,
                    use_container_width=True,
                    hide_index=True
                )

                csv_data = df.to_csv(
                    index=False
                ).encode("utf-8-sig")

                st.download_button(
                    label="📥 Download Candidates Ranking CSV",
                    data=csv_data,
                    file_name="candidates_ranking.csv",
                    mime="text/csv"
                )

                st.divider()

                st.header("👤 Individual Candidate Reports")

                for rank, candidate in enumerate(
                    filtered_candidates,
                    start=1
                ):

                    display_candidate_report(
                        candidate,
                        rank
                    )

            else:

                st.warning(
                    "No candidates match your search or filter."
                )

            st.info(
                "Note: Match scores are based on skill matching only. "
                "They should support human review, not make automatic hiring decisions."
            )

        else:

            st.warning(
                "No new candidates were analyzed. "
                "All uploaded files may have been duplicates or failed processing."
            )


# ==========================================
# PAGE 2: SAVED CANDIDATES
# ==========================================

elif page == "Saved Candidates":

    st.header("💾 Saved Candidates")

    st.write(
        "View all candidates saved permanently in the SQLite database."
    )

    saved_candidates = get_all_candidates()

    if saved_candidates:

        saved_candidates = sorted(
            saved_candidates,
            key=lambda candidate: candidate["score"] or 0,
            reverse=True
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Total Saved Candidates",
            len(saved_candidates)
        )

        average_score = sum(
            candidate["score"] or 0
            for candidate in saved_candidates
        ) / len(saved_candidates)

        col2.metric(
            "Average Match Score",
            f"{average_score:.2f}%"
        )

        col3.metric(
            "Highest Match Score",
            f"{saved_candidates[0]['score']:.2f}%"
        )

        st.divider()

        st.subheader("🔎 Advanced Search & Filter")

        col1, col2 = st.columns(2)

        with col1:

            search_name = st.text_input(
                "Search by Candidate Name",
                key="saved_search"
            )

        with col2:

            selected_level = st.selectbox(
                "Filter by Match Level",
                ["All", "High", "Medium", "Low"],
                key="saved_level"
            )

        min_score = st.slider(
            "Minimum Match Score",
            min_value=0,
            max_value=100,
            value=0,
            step=5
        )

        selected_skills = st.multiselect(
            "Required Technical Skills",
            options=SKILLS,
            help="Candidates must have ALL selected skills."
        )

        selected_experience = st.selectbox(
            "Filter by Work Experience",
            [
                "All",
                "Experienced",
                "Entry Level",
                "No Experience Listed"
            ],
            help="Filter candidates based on their recorded work experience."
        )

        filtered_candidates = filter_candidates(
            saved_candidates,
            search_name,
            selected_level,
            min_score,
            selected_skills,
            selected_experience
        )

        st.write(
            f"Showing {len(filtered_candidates)} "
            f"of {len(saved_candidates)} candidates."
        )

        if filtered_candidates:

            table_data = []

            for candidate in filtered_candidates:

                table_data.append({

                    "ID": candidate["id"],

                    "Candidate": candidate["name"],

                    "File": candidate["file_name"],

                    "Match Score": f"{candidate['score']:.2f}%",

                    "Level": candidate["level"],

                    "Experience": get_experience_status(candidate),

                    "Created At": candidate["created_at"]

                })

            saved_df = pd.DataFrame(table_data)

            st.dataframe(
                saved_df,
                use_container_width=True,
                hide_index=True
            )

            st.divider()

            st.header("👤 Saved Candidate Reports")

            for candidate in filtered_candidates:

                display_candidate_report(candidate)

                with st.container(border=True):

                    st.warning(
                        f"Delete candidate: {candidate['name']}?"
                    )

                    confirm_delete = st.checkbox(
                        "I confirm that I want to delete this candidate",
                        key=f"confirm_delete_{candidate['id']}"
                    )

                    if st.button(
                        "🗑️ Delete Candidate",
                        key=f"delete_{candidate['id']}",
                        disabled=not confirm_delete
                    ):

                        delete_candidate(candidate["id"])

                        st.success(
                            f"{candidate['name']} has been deleted successfully."
                        )

                        st.rerun()

            csv_data = saved_df.to_csv(
                index=False
            ).encode("utf-8-sig")

            st.download_button(
                label="📥 Download Saved Candidates CSV",
                data=csv_data,
                file_name="saved_candidates.csv",
                mime="text/csv"
            )

        else:

            st.warning(
                "No candidates match your search or filter."
            )

    else:

        st.info(
            "No saved candidates found. "
            "Analyze CVs first to add candidates."
        )


# ==========================================
# PAGE 3: DASHBOARD
# ==========================================

elif page == "Dashboard":

    st.header("📊 System Dashboard")

    saved_candidates = get_all_candidates()

    if saved_candidates:

        total_candidates = len(saved_candidates)

        average_score = sum(
            candidate["score"] or 0
            for candidate in saved_candidates
        ) / total_candidates

        highest_score = max(
            candidate["score"] or 0
            for candidate in saved_candidates
        )

        high_candidates = sum(
            1 for candidate in saved_candidates
            if candidate["level"] == "High"
        )

        medium_candidates = sum(
            1 for candidate in saved_candidates
            if candidate["level"] == "Medium"
        )

        low_candidates = sum(
            1 for candidate in saved_candidates
            if candidate["level"] == "Low"
        )

        st.subheader("📌 General Statistics")

        col1, col2, col3, col4 = st.columns(4)

        col1.metric("Total Candidates", total_candidates)

        col2.metric(
            "Average Match Score",
            f"{average_score:.2f}%"
        )

        col3.metric(
            "Highest Match Score",
            f"{highest_score:.2f}%"
        )

        col4.metric(
            "High-Level Candidates",
            high_candidates
        )

        st.divider()

        st.subheader("📈 Candidate Evaluation Levels")

        level_data = pd.DataFrame({

            "Level": ["High", "Medium", "Low"],

            "Candidates": [
                high_candidates,
                medium_candidates,
                low_candidates
            ]

        })

        st.bar_chart(
            level_data.set_index("Level")
        )

        st.divider()

        st.subheader("🏆 Top 5 Candidates")

        top_candidates = sorted(
            saved_candidates,
            key=lambda candidate: candidate["score"] or 0,
            reverse=True
        )[:5]

        top_data = []

        for rank, candidate in enumerate(
            top_candidates,
            start=1
        ):

            top_data.append({

                "Rank": rank,

                "Candidate": candidate["name"],

                "Match Score": f"{candidate['score']:.2f}%",

                "Level": candidate["level"]

            })

        st.dataframe(
            pd.DataFrame(top_data),
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        st.subheader("💼 Work Experience Analytics")

        experience_counts = {
            "Experienced": 0,
            "Entry Level": 0,
            "No Experience Listed": 0,
            "Unknown": 0
        }

        for candidate in saved_candidates:

            status = get_experience_status(candidate)

            if status not in experience_counts:
                experience_counts[status] = 0

            experience_counts[status] += 1

        experience_data = pd.DataFrame({

            "Experience Status": list(
                experience_counts.keys()
            ),

            "Candidates": list(
                experience_counts.values()
            )

        })

        col1, col2 = st.columns(2)

        with col1:

            st.bar_chart(
                experience_data.set_index(
                    "Experience Status"
                )
            )

        with col2:

            st.dataframe(
                experience_data,
                use_container_width=True,
                hide_index=True
            )

        st.divider()

        st.subheader("📊 Average Match Score by Level")

        score_by_level = []

        for level in ["High", "Medium", "Low"]:

            level_candidates = [
                candidate
                for candidate in saved_candidates
                if candidate["level"] == level
            ]

            if level_candidates:

                level_average = sum(
                    candidate["score"] or 0
                    for candidate in level_candidates
                ) / len(level_candidates)

            else:

                level_average = 0

            score_by_level.append({

                "Level": level,

                "Average Score": round(
                    level_average,
                    2
                )

            })

        score_level_df = pd.DataFrame(
            score_by_level
        )

        st.bar_chart(
            score_level_df.set_index("Level")
        )

        st.dataframe(
            score_level_df,
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        st.subheader("💻 Most Common Technical Skills")

        skill_counts = {}

        for candidate in saved_candidates:

            details = candidate.get("details") or {}

            if not isinstance(details, dict):
                continue

            candidate_skills = details.get(
                "technical_skills",
                []
            )

            if isinstance(candidate_skills, str):
                candidate_skills = [candidate_skills]

            if not isinstance(candidate_skills, list):
                continue

            unique_skills = set()

            for skill in candidate_skills:

                if isinstance(skill, str) and skill.strip():

                    unique_skills.add(
                        skill.strip().title()
                    )

            for skill in unique_skills:

                skill_counts[skill] = (
                    skill_counts.get(skill, 0) + 1
                )

        if skill_counts:

            sorted_skills = sorted(
                skill_counts.items(),
                key=lambda item: item[1],
                reverse=True
            )

            top_skills = sorted_skills[:10]

            skills_data = pd.DataFrame({

                "Skill": [
                    item[0] for item in top_skills
                ],

                "Candidates": [
                    item[1] for item in top_skills
                ]

            })

            col1, col2 = st.columns(2)

            with col1:

                st.write("**Top 10 Most Common Skills**")

                st.bar_chart(
                    skills_data.set_index("Skill")
                )

            with col2:

                st.write("**Skills Statistics**")

                st.dataframe(
                    skills_data,
                    use_container_width=True,
                    hide_index=True
                )

            st.caption(
                "Each skill is counted once per candidate."
            )

        else:

            st.info(
                "No technical skills found in saved candidates."
            )

        st.divider()

        st.subheader("🎯 Skill Prevalence Among Candidates")

        if skill_counts:

            prevalence_data = []

            for skill, count in sorted_skills:

                percentage = (
                    count / total_candidates
                ) * 100

                prevalence_data.append({

                    "Skill": skill,

                    "Candidates": count,

                    "Percentage": f"{percentage:.2f}%"

                })

            prevalence_df = pd.DataFrame(
                prevalence_data
            )

            st.dataframe(
                prevalence_df,
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "No skill prevalence data available."
            )

        st.divider()

        st.subheader("📋 Analytics Summary")

        most_common_skill = (
            sorted_skills[0][0]
            if skill_counts
            else "Not Available"
        )

        most_common_experience = max(
            experience_counts,
            key=experience_counts.get
        )

        summary_col1, summary_col2, summary_col3 = st.columns(3)

        summary_col1.metric(
            "Most Common Skill",
            most_common_skill
        )

        summary_col2.metric(
            "Most Common Experience Status",
            most_common_experience
        )

        summary_col3.metric(
            "Total Different Skills",
            len(skill_counts)
        )

        st.info(
            "Analytics are calculated from the candidates currently "
            "stored in the database. Match scores are based on skill "
            "matching and should support human review, not replace it."
        )

    else:

        st.info(
            "No candidates have been saved yet. "
            "Start by analyzing CVs."
        )


# ==========================================
# PAGE 4: COMPARE CANDIDATES
# ==========================================

elif page == "Compare Candidates":

    st.header("⚖️ Compare Candidates")

    st.write(
        "Select candidates to compare their skills, scores, "
        "education, experience and projects."
    )

    saved_candidates = get_all_candidates()

    if len(saved_candidates) < 2:

        st.warning(
            "You need at least two saved candidates to compare."
        )

        st.info(
            "Go to CV Analysis and analyze at least two CVs first."
        )

    else:

        saved_candidates = sorted(
            saved_candidates,
            key=lambda candidate: candidate["score"] or 0,
            reverse=True
        )

        candidate_lookup = {
            candidate["id"]: candidate
            for candidate in saved_candidates
        }

        candidate_ids = list(candidate_lookup.keys())

        st.subheader("👥 Select Candidates")

        selected_ids = st.multiselect(
            "Choose candidates for comparison",
            options=candidate_ids,
            default=[],
            format_func=lambda candidate_id: (
                f"{candidate_lookup[candidate_id]['name']} "
                f"(ID: {candidate_id}) - "
                f"{candidate_lookup[candidate_id]['score']:.2f}%"
            ),
            max_selections=4
        )

        if len(selected_ids) < 2:

            st.info(
                "Please select at least two candidates."
            )

        else:

            selected_candidates = [
                candidate_lookup[candidate_id]
                for candidate_id in selected_ids
            ]

            st.divider()

            st.subheader("📊 Match Score Comparison")

            comparison_data = []

            for candidate in selected_candidates:

                comparison_data.append({

                    "Candidate": candidate["name"],

                    "ID": candidate["id"],

                    "Match Score": candidate["score"],

                    "Level": candidate["level"],

                    "Matched Skills": len(
                        candidate["matched_skills"]
                    ),

                    "Missing Skills": len(
                        candidate["missing_skills"]
                    )

                })

            comparison_df = pd.DataFrame(
                comparison_data
            )

            st.dataframe(
                comparison_df,
                use_container_width=True,
                hide_index=True
            )

            chart_data = pd.DataFrame({

                "Candidate": [
                    f"{candidate['name']} (ID: {candidate['id']})"
                    for candidate in selected_candidates
                ],

                "Match Score": [
                    candidate["score"]
                    for candidate in selected_candidates
                ]

            })

            st.bar_chart(
                chart_data.set_index("Candidate")
            )

            st.divider()

            best_candidate = max(
                selected_candidates,
                key=lambda candidate: candidate["score"] or 0
            )

            st.success(
                f"🏆 Highest Match Score: "
                f"{best_candidate['name']} "
                f"({best_candidate['score']:.2f}%)"
            )

            st.caption(
                "This result is based on skill matching only. "
                "It should not be treated as an automatic hiring decision."
            )

            st.divider()

            st.subheader("🔍 Detailed Candidate Comparison")

            columns = st.columns(len(selected_candidates))

            for index, candidate in enumerate(selected_candidates):

                details = candidate.get("details") or {}

                if not isinstance(details, dict):
                    details = {}

                with columns[index]:

                    st.markdown(
                        f"### {candidate['name']}"
                    )

                    st.caption(
                        f"Candidate ID: {candidate['id']}"
                    )

                    st.metric(
                        "Match Score",
                        f"{candidate['score']:.2f}%"
                    )

                    st.progress(
                        max(
                            0.0,
                            min(1.0, candidate["score"] / 100)
                        )
                    )

                    st.write(
                        f"**Level:** {candidate['level']}"
                    )

                    st.write(
                        f"**File:** {candidate['file_name']}"
                    )

                    st.write(
                        f"**Experience Status:** "
                        f"{get_experience_status(candidate)}"
                    )

                    st.divider()

                    st.markdown("#### ✅ Matched Skills")

                    if candidate["matched_skills"]:

                        for skill in candidate["matched_skills"]:
                            st.success(skill)

                    else:

                        st.info("No matched skills.")

                    st.markdown("#### ❌ Missing Skills")

                    if candidate["missing_skills"]:

                        for skill in candidate["missing_skills"]:
                            st.error(skill)

                    else:

                        st.success("No missing skills.")

                    st.divider()

                    st.markdown("#### 💻 Technical Skills")

                    st.write(
                        format_comparison_value(
                            details.get("technical_skills", [])
                        )
                    )

                    st.markdown("#### 🤝 Soft Skills")

                    st.write(
                        format_comparison_value(
                            details.get("soft_skills", [])
                        )
                    )

                    st.markdown("#### 🎓 Education")

                    st.write(
                        format_comparison_value(
                            details.get("education", [])
                        )
                    )

                    st.markdown("#### 💼 Experience")

                    st.write(
                        format_comparison_value(
                            details.get("experience", [])
                        )
                    )

                    st.markdown("#### 🚀 Projects")

                    st.write(
                        format_comparison_value(
                            details.get("projects", [])
                        )
                    )

                    st.markdown("#### 📜 Certifications")

                    st.write(
                        format_comparison_value(
                            details.get("certifications", [])
                        )
                    )

                    st.markdown("#### 🌐 Languages")

                    st.write(
                        format_comparison_value(
                            details.get("languages", [])
                        )
                    )

            st.divider()

            st.subheader("📥 Export Comparison")

            comparison_report = {

                "comparison_date": str(
                    pd.Timestamp.now()
                ),

                "candidates": [

                    {
                        "candidate_id": candidate["id"],

                        "name": candidate["name"],

                        "file_name": candidate["file_name"],

                        "match_score": candidate["score"],

                        "level": candidate["level"],

                        "matched_skills": candidate["matched_skills"],

                        "missing_skills": candidate["missing_skills"],

                        "details": candidate["details"]

                    }

                    for candidate in selected_candidates

                ]

            }

            comparison_json = json.dumps(
                comparison_report,
                ensure_ascii=False,
                indent=4
            )

            st.download_button(
                label="📥 Download Comparison Report (JSON)",
                data=comparison_json,
                file_name="candidates_comparison.json",
                mime="application/json",
                use_container_width=True
            )


# ==========================================
# PAGE 5: JOB MANAGEMENT
# ==========================================

elif page == "Job Management":

    st.header("💼 Job Description Management")

    st.write(
        "Create, view, edit and manage your saved job descriptions."
    )

    st.divider()

    # ==========================================
    # ADD NEW JOB
    # ==========================================

    st.subheader("➕ Add New Job")

    with st.form("add_job_form", clear_on_submit=True):

        new_job_title = st.text_input(
            "Job Title",
            placeholder="Example: Python Developer"
        )

        new_job_description = st.text_area(
            "Job Description",
            placeholder=(
                "Enter job responsibilities, qualifications "
                "and required technical skills..."
            ),
            height=200
        )

        submit_new_job = st.form_submit_button(
            "💾 Save Job",
            use_container_width=True
        )

        if submit_new_job:

            if not new_job_title.strip():

                st.error("Please enter a job title.")

            elif not new_job_description.strip():

                st.error("Please enter a job description.")

            else:

                job_skills = extract_required_skills(
                    new_job_description
                )

                job_id = save_job_description(
                    new_job_title.strip(),
                    new_job_description.strip(),
                    job_skills
                )

                st.success(
                    f"Job '{new_job_title}' saved successfully!"
                )

                st.write(
                    f"Job ID: {job_id}"
                )

                if job_skills:

                    st.write(
                        "**Detected Skills:** "
                        + ", ".join(job_skills)
                    )

                else:

                    st.warning(
                        "No supported skills were detected. "
                        "You can still save this job, but it cannot "
                        "be used for skill-based matching until "
                        "supported skills are included."
                    )

                st.rerun()

    st.divider()

    # ==========================================
    # VIEW SAVED JOBS
    # ==========================================

    st.subheader("📚 Saved Job Descriptions")

    saved_jobs = get_all_job_descriptions()

    if not saved_jobs:

        st.info(
            "No jobs saved yet. Add your first job above."
        )

    else:

        st.metric(
            "Total Saved Jobs",
            len(saved_jobs)
        )

        for job in saved_jobs:

            with st.expander(
                f"💼 {job['title']} (Job ID: {job['id']})"
            ):

                # ==================================
                # JOB DESCRIPTION
                # ==================================

                st.write("**Job Description:**")

                st.write(job["description"])

                st.write("**Required Skills:**")

                if job["required_skills"]:

                    st.write(
                        ", ".join(job["required_skills"])
                    )

                else:

                    st.info("No supported skills detected.")

                st.caption(
                    f"Created At: {job['created_at']}"
                )

                st.divider()

                # ==================================
                # JOB CANDIDATES
                # ==================================

                st.markdown("## 👥 Job Candidates")

                job_candidates = get_candidates_by_job(
                    job["id"]
                )

                if job_candidates:

                    job_candidates = sorted(
                        job_candidates,
                        key=lambda candidate: candidate.get("score") or 0,
                        reverse=True
                    )

                    total_job_candidates = len(job_candidates)

                    average_job_score = sum(
                        candidate.get("score") or 0
                        for candidate in job_candidates
                    ) / total_job_candidates

                    highest_job_score = (
                        job_candidates[0].get("score") or 0
                    )

                    col1, col2, col3 = st.columns(3)

                    col1.metric(
                        "Total Applicants",
                        total_job_candidates
                    )

                    col2.metric(
                        "Average Match Score",
                        f"{average_job_score:.2f}%"
                    )

                    col3.metric(
                        "Highest Match Score",
                        f"{highest_job_score:.2f}%"
                    )

                    st.markdown("### 🏆 Applicants Ranking")

                    ranking_data = []

                    for rank, candidate in enumerate(
                        job_candidates,
                        start=1
                    ):

                        ranking_data.append({

                            "Rank": rank,

                            "Candidate ID": candidate["id"],

                            "Candidate Name": candidate["name"],

                            "Match Score": (
                                f"{candidate['score']:.2f}%"
                            ),

                            "Level": candidate["level"],

                            "Matched Skills": len(
                                candidate["matched_skills"]
                            ),

                            "Missing Skills": len(
                                candidate["missing_skills"]
                            ),

                            "Experience": get_experience_status(
                                candidate
                            )

                        })

                    job_df = pd.DataFrame(ranking_data)

                    st.dataframe(
                        job_df,
                        use_container_width=True,
                        hide_index=True
                    )

                    # ==================================
                    # EXPORT JOB CANDIDATES
                    # ==================================

                    csv_data = job_df.to_csv(
                        index=False
                    ).encode("utf-8-sig")

                    st.download_button(
                        label="📥 Download Job Applicants CSV",
                        data=csv_data,
                        file_name=f"job_{job['id']}_applicants.csv",
                        mime="text/csv",
                        key=f"download_job_csv_{job['id']}"
                    )

                    st.divider()

                    # ==================================
                    # INDIVIDUAL REPORTS
                    # ==================================

                    st.markdown("### 📄 Applicant Reports")

                    for rank, candidate in enumerate(
                        job_candidates,
                        start=1
                    ):

                        display_candidate_report(
                            candidate,
                            rank,
                            job_title=job["title"]
                        )

                else:

                    st.info(
                        "No candidates have been analyzed for this job yet. "
                        "Go to CV Analysis and select this job."
                    )

                st.divider()

                # ==================================
                # EDIT JOB
                # ==================================

                st.markdown("### ✏️ Edit Job")

                with st.form(
                    f"edit_job_form_{job['id']}"
                ):

                    edited_title = st.text_input(
                        "Job Title",
                        value=job["title"],
                        key=f"edit_title_{job['id']}"
                    )

                    edited_description = st.text_area(
                        "Job Description",
                        value=job["description"],
                        height=200,
                        key=f"edit_description_{job['id']}"
                    )

                    update_button = st.form_submit_button(
                        "💾 Update Job"
                    )

                    if update_button:

                        if not edited_title.strip():

                            st.error(
                                "Job title cannot be empty."
                            )

                        elif not edited_description.strip():

                            st.error(
                                "Job description cannot be empty."
                            )

                        else:

                            updated_skills = extract_required_skills(
                                edited_description
                            )

                            update_job_description(
                                job["id"],
                                edited_title.strip(),
                                edited_description.strip(),
                                updated_skills
                            )

                            st.success(
                                "Job updated successfully!"
                            )

                            st.rerun()

                st.divider()

                # ==================================
                # DELETE JOB
                # ==================================

                st.markdown("### 🗑️ Delete Job")

                confirm_delete_job = st.checkbox(
                    "I confirm that I want to delete this job.",
                    key=f"confirm_delete_job_{job['id']}"
                )

                if st.button(
                    "Delete Job",
                    key=f"delete_job_{job['id']}",
                    disabled=not confirm_delete_job
                ):

                    delete_job_description(
                        job["id"]
                    )

                    st.success(
                        "Job deleted successfully."
                    )

                    st.rerun()


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "AI Recruitment System | "
    "Powered by Python, Streamlit, Ollama and SQLite"
)