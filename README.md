# AutomateJob

Automated job application pipeline for Product Manager roles. Scrapes job boards, filters for visa sponsorship, generates tailored cover letters, and auto-applies — all for free using Groq/OpenRouter LLMs.

## Features

- **Multi-platform scraping**: Greenhouse, Lever, LinkedIn, Climatebase, ClimateTechList
- **Smart filtering**: Visa sponsorship detection (keyword + AI), PM role matching
- **Auto-apply**: Submits applications via APIs and browser automation
- **AI-powered**: Tailored cover letters and screening question answers (free via Groq)
- **Streamlit dashboard**: Easy config and monitoring for non-tech users
- **Rate limiting**: Per-platform limits with random delays to avoid bans
- **Deduplication**: SQLite database tracks all jobs and applications

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. Configure

Copy all `.example` files to their real names and fill in your private data:

```bash
cp .env.example .env
cp config/settings.example.yaml config/settings.yaml
cp config/companies.example.yaml config/companies.yaml
cp config/qa_answers.example.yaml config/qa_answers.yaml
```

The real config files (`settings.yaml`, `companies.yaml`, `qa_answers.yaml`) are **gitignored** — your personal data never gets pushed to GitHub. Only the `.example` templates are tracked in git.

Get free API keys:
- **Groq**: https://console.groq.com (free tier, no credit card)
- **OpenRouter**: https://openrouter.ai (free models available)

### 3. Add your documents

Place in the `data/` folder:
- `resume.pdf` — your resume
- `resume.txt` — plain text version of your resume (for AI context)
- `cover_letter_template.txt` — base cover letter template (optional)

### 4. Edit your profile

Edit `config/settings.yaml` with your personal info, target roles, and preferences.

### 5. Run

```bash
# Dry run (scrape + filter, no submissions)
python -m src.main --dry-run --once

# Single cycle (live)
python -m src.main --once

# Continuous mode (polls every 15 min)
python -m src.main

# Dashboard
streamlit run dashboard/app.py
```

### 6. LinkedIn setup (one-time)

For LinkedIn Easy Apply, run the login helper to save cookies:

```bash
python -c "from src.appliers.linkedin import linkedin_login_helper; linkedin_login_helper()"
```

## Architecture

```
[Job Boards] --> [Scrapers] --> [Filter Engine] --> [AI Matcher] --> [Auto-Applier] --> [DB Logger]
                                  |                    |                                    |
                              (visa filter)     (Groq/OpenRouter)                    [Streamlit Dashboard]
```

## Configuration

### Target Roles (config/settings.yaml)

Customize which PM titles to target and exclude.

### Companies (config/companies.yaml)

Add Greenhouse/Lever board IDs for specific companies you want to monitor.

### Q&A Answers (config/qa_answers.yaml)

Pre-fill answers to common screening questions (work authorization, salary, etc.).

## Rate Limits

| Platform | Max/hour | Max/day | Delay between apps |
|----------|----------|---------|-------------------|
| Greenhouse | 30 | 200 | 5-10s |
| Lever | 30 | 200 | 5-10s |
| LinkedIn | 5 | 25 | 2-5 min |
| Climatebase | 10 | 50 | 30-60s |

## Cost

**$0** — uses free Groq and OpenRouter LLM APIs. No paid services required.
