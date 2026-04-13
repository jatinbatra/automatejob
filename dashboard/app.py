"""AutomateJob Dashboard — Streamlit UI for monitoring and configuration.

Run with: streamlit run dashboard/app.py
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

import yaml

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from src.db.database import get_session, get_stats, init_db
from src.db.models import Application, Job, Log

# Page config
st.set_page_config(page_title="AutomateJob", page_icon="🎯", layout="wide")

CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config")
SETTINGS_PATH = os.path.join(CONFIG_DIR, "settings.yaml")
SETTINGS_EXAMPLE_PATH = os.path.join(CONFIG_DIR, "settings.example.yaml")


def load_settings():
    path = SETTINGS_PATH if os.path.exists(SETTINGS_PATH) else SETTINGS_EXAMPLE_PATH
    with open(path, "r") as f:
        return yaml.safe_load(f) or {}


def save_settings(settings):
    with open(SETTINGS_PATH, "w") as f:
        yaml.dump(settings, f, default_flow_style=False, sort_keys=False)


# Sidebar navigation
page = st.sidebar.selectbox("Navigate", [
    "Dashboard",
    "Jobs Feed",
    "Applications",
    "Settings",
    "Logs",
])

# Initialize DB
engine = init_db()
session = get_session(engine)

# ─── DASHBOARD PAGE ───
if page == "Dashboard":
    st.title("AutomateJob Dashboard")
    st.markdown("Automated job application pipeline for Product Manager roles")

    stats = get_stats(session)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Jobs Found", stats["total_jobs_found"])
    col2.metric("Applied", stats["total_applied"])
    col3.metric("Skipped", stats["total_skipped"])
    col4.metric("Errors", stats["total_errors"])

    st.divider()

    # Recent applications
    st.subheader("Recent Applications")
    recent_apps = (
        session.query(Application)
        .order_by(Application.applied_at.desc())
        .limit(10)
        .all()
    )

    if recent_apps:
        for app in recent_apps:
            job = app.job
            status_icon = "✅" if app.status == "submitted" else "❌"
            st.markdown(
                f"{status_icon} **{job.company}** — {job.title} "
                f"({job.source}) — {app.applied_at.strftime('%Y-%m-%d %H:%M') if app.applied_at else 'N/A'}"
            )
            if app.error_msg:
                st.caption(f"Error: {app.error_msg}")
    else:
        st.info("No applications yet. Start the automation to begin applying!")

    st.divider()

    # Quick actions
    st.subheader("Quick Actions")
    col_a, col_b, col_c = st.columns(3)

    with col_a:
        if st.button("Run One Cycle (Dry Run)"):
            st.info("Running dry-run cycle...")
            result = subprocess.run(
                [sys.executable, "-m", "src.main", "--once", "--dry-run"],
                capture_output=True, text=True, cwd=os.path.dirname(os.path.dirname(__file__)),
                timeout=300,
            )
            st.code(result.stdout[-2000:] if result.stdout else "No output")
            if result.returncode != 0:
                st.error(result.stderr[-1000:] if result.stderr else "Unknown error")

    with col_b:
        if st.button("Run One Cycle (LIVE)"):
            st.warning("This will submit real applications!")
            result = subprocess.run(
                [sys.executable, "-m", "src.main", "--once"],
                capture_output=True, text=True, cwd=os.path.dirname(os.path.dirname(__file__)),
                timeout=600,
            )
            st.code(result.stdout[-2000:] if result.stdout else "No output")

    with col_c:
        if st.button("Refresh Stats"):
            st.rerun()


# ─── JOBS FEED PAGE ───
elif page == "Jobs Feed":
    st.title("Jobs Feed")

    # Filters
    col1, col2, col3 = st.columns(3)
    with col1:
        status_filter = st.selectbox("Status", ["all", "new", "filtered", "applied", "skipped", "error"])
    with col2:
        source_filter = st.selectbox("Source", ["all", "greenhouse", "lever", "linkedin", "climatebase", "climatetechlist"])
    with col3:
        sort_by = st.selectbox("Sort", ["Newest first", "Highest role score", "Highest visa score"])

    # Query
    query = session.query(Job)
    if status_filter != "all":
        query = query.filter(Job.status == status_filter)
    if source_filter != "all":
        query = query.filter(Job.source == source_filter)

    if sort_by == "Newest first":
        query = query.order_by(Job.discovered_at.desc())
    elif sort_by == "Highest role score":
        query = query.order_by(Job.role_score.desc())
    else:
        query = query.order_by(Job.visa_score.desc())

    jobs = query.limit(100).all()

    st.markdown(f"**{len(jobs)} jobs** (showing max 100)")

    for job in jobs:
        with st.expander(f"{'✅' if job.status == 'applied' else '🔵' if job.status == 'filtered' else '⏭️'} {job.company} — {job.title} ({job.source})"):
            col1, col2, col3, col4 = st.columns(4)
            col1.write(f"**Location:** {job.location or 'N/A'}")
            col2.write(f"**Role Score:** {job.role_score:.1f}")
            col3.write(f"**Visa Score:** {job.visa_score:.1f}")
            col4.write(f"**Status:** {job.status}")

            if job.url:
                st.markdown(f"[View Job Posting]({job.url})")

            if job.description:
                st.text_area("Description", job.description[:1000], height=150, key=f"desc_{job.id}", disabled=True)


# ─── APPLICATIONS PAGE ───
elif page == "Applications":
    st.title("Application History")

    apps = (
        session.query(Application)
        .order_by(Application.applied_at.desc())
        .limit(100)
        .all()
    )

    st.markdown(f"**{len(apps)} applications**")

    for app in apps:
        job = app.job
        status_icon = "✅" if app.status == "submitted" else "❌"

        with st.expander(f"{status_icon} {job.company} — {job.title} — {app.applied_at.strftime('%Y-%m-%d %H:%M') if app.applied_at else 'N/A'}"):
            st.write(f"**Source:** {job.source}")
            st.write(f"**Status:** {app.status}")

            if app.error_msg:
                st.error(f"Error: {app.error_msg}")

            if app.cover_letter_used:
                st.text_area("Cover Letter", app.cover_letter_used, height=200, key=f"cl_{app.id}", disabled=True)

            if app.answers_json:
                st.json(json.loads(app.answers_json))

            if job.url:
                st.markdown(f"[View Job]({job.url})")


# ─── SETTINGS PAGE ───
elif page == "Settings":
    st.title("Settings")

    settings = load_settings()

    st.subheader("Profile")
    profile = settings.get("profile", {})

    col1, col2 = st.columns(2)
    with col1:
        profile["first_name"] = st.text_input("First Name", profile.get("first_name", ""))
        profile["email"] = st.text_input("Email", profile.get("email", ""))
        profile["location"] = st.text_input("Location", profile.get("location", ""))
        profile["linkedin_url"] = st.text_input("LinkedIn URL", profile.get("linkedin_url", ""))
    with col2:
        profile["last_name"] = st.text_input("Last Name", profile.get("last_name", ""))
        profile["phone"] = st.text_input("Phone", profile.get("phone", ""))
        profile["visa_status"] = st.text_input("Visa Status", profile.get("visa_status", "F1 STEM OPT"))
        profile["portfolio_url"] = st.text_input("Portfolio URL", profile.get("portfolio_url", ""))

    settings["profile"] = profile

    st.divider()
    st.subheader("Target Roles")
    target_roles = settings.get("target_roles", {})
    include_str = st.text_area(
        "Include (one per line)",
        "\n".join(target_roles.get("include", [])),
        height=150,
    )
    exclude_str = st.text_area(
        "Exclude (one per line)",
        "\n".join(target_roles.get("exclude", [])),
        height=100,
    )
    settings["target_roles"] = {
        "include": [r.strip() for r in include_str.split("\n") if r.strip()],
        "exclude": [r.strip() for r in exclude_str.split("\n") if r.strip()],
    }

    st.divider()
    st.subheader("Automation")
    automation = settings.get("automation", {})
    automation["poll_interval_minutes"] = st.number_input(
        "Poll Interval (minutes)", value=automation.get("poll_interval_minutes", 15), min_value=5, max_value=120,
    )
    automation["max_applications_per_day"] = st.number_input(
        "Max Applications Per Day", value=automation.get("max_applications_per_day", 50), min_value=1, max_value=200,
    )

    st.write("**Enabled Platforms:**")
    platforms = automation.get("platforms", {})
    platforms["greenhouse"] = st.checkbox("Greenhouse", value=platforms.get("greenhouse", True))
    platforms["lever"] = st.checkbox("Lever", value=platforms.get("lever", True))
    platforms["linkedin"] = st.checkbox("LinkedIn", value=platforms.get("linkedin", True))
    platforms["climatebase"] = st.checkbox("Climatebase", value=platforms.get("climatebase", True))
    platforms["climatetechlist"] = st.checkbox("ClimateTechList", value=platforms.get("climatetechlist", True))
    automation["platforms"] = platforms
    settings["automation"] = automation

    st.divider()
    if st.button("Save Settings"):
        save_settings(settings)
        st.success("Settings saved!")


# ─── LOGS PAGE ───
elif page == "Logs":
    st.title("Logs")

    log_level = st.selectbox("Level", ["all", "INFO", "WARNING", "ERROR"])

    query = session.query(Log).order_by(Log.timestamp.desc())
    if log_level != "all":
        query = query.filter(Log.level == log_level)

    logs = query.limit(200).all()

    for log in logs:
        level_icon = {"INFO": "ℹ️", "WARNING": "⚠️", "ERROR": "❌", "DEBUG": "🔍"}.get(log.level, "")
        st.markdown(
            f"`{log.timestamp.strftime('%Y-%m-%d %H:%M:%S') if log.timestamp else ''}` "
            f"{level_icon} **[{log.source or 'system'}]** {log.message}"
        )

session.close()
