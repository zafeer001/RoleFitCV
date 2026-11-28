from collections import Counter
from datetime import datetime, timezone
import json
import os
import re
from urllib.parse import quote_plus, urlencode
from urllib.request import Request, urlopen
from google import genai
from google.genai import types

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "will", "would", "can", "could", "should", "may",
    "into", "over", "under", "your", "you", "our", "their", "they", "them",
    "about", "more", "most", "some", "such", "than", "then", "also", "only",
    "using", "used", "work", "working", "role", "job", "team", "experience",
    "required", "preferred", "strong", "good", "knowledge", "ability", "skills",
    "including", "etc", "via", "per", "year", "years", "candidate", "looking",
    "of", "to", "or", "as", "in", "on", "at", "by", "an", "a", "is", "be",
    "we", "us", "it", "its", "who", "what", "when", "where", "why", "how",
    "all", "any", "both", "each", "few", "other", "out", "up", "down",
    "understanding", "familiarity", "proficiency", "hands", "must", "plus"
}

SKILL_KEYWORDS = {
    "python", "java", "javascript", "typescript", "c++", "c#", "sql", "mysql",
    "postgresql", "sqlite", "mongodb", "nosql", "html", "css", "flask", "django",
    "fastapi", "spring", "react", "node", "nodejs", "rest", "restful", "api",
    "apis", "git", "github", "docker", "kubernetes", "aws", "azure", "gcp",
    "linux", "bash", "pytest", "unittest", "testing", "automation", "debugging",
    "data", "analytics", "pandas", "numpy", "nlp", "ocr", "machine", "learning",
    "backend", "frontend", "fullstack", "full-stack", "microservices", "ci/cd",
    "agile", "scrum", "oop", "dsa", "algorithms", "structures"
}

SKILL_DISPLAY = {
    "python": "Python", "java": "Java", "javascript": "JavaScript",
    "typescript": "TypeScript", "c++": "C++", "c#": "C#", "sql": "SQL",
    "mysql": "MySQL", "postgresql": "PostgreSQL", "sqlite": "SQLite",
    "mongodb": "MongoDB", "nosql": "NoSQL", "html": "HTML", "css": "CSS",
    "flask": "Flask", "django": "Django", "fastapi": "FastAPI",
    "spring": "Spring", "react": "React", "node": "Node.js",
    "nodejs": "Node.js", "rest": "REST APIs", "restful": "RESTful APIs",
    "api": "APIs", "apis": "APIs", "git": "Git", "github": "GitHub",
    "docker": "Docker", "kubernetes": "Kubernetes", "aws": "AWS",
    "azure": "Azure", "gcp": "GCP", "linux": "Linux", "bash": "Bash",
    "pytest": "pytest", "unittest": "unittest", "testing": "Testing",
    "automation": "Automation", "debugging": "Debugging",
    "data": "Data Processing", "analytics": "Analytics", "pandas": "Pandas",
    "numpy": "NumPy", "nlp": "NLP", "ocr": "OCR",
    "machine": "Machine Learning", "learning": "Machine Learning",
    "backend": "Backend", "frontend": "Frontend", "fullstack": "Full-Stack",
    "full-stack": "Full-Stack", "microservices": "Microservices",
    "ci/cd": "CI/CD", "agile": "Agile", "scrum": "Scrum", "oop": "OOP",
    "dsa": "DSA", "algorithms": "Algorithms", "structures": "Data Structures",
}

ACTION_VERBS = {
    "built", "developed", "created", "designed", "implemented", "automated",
    "analyzed", "optimized", "improved", "tested", "deployed", "managed",
    "extracted", "processed", "integrated", "debugged", "configured"
}

SECTIONS = ["education", "skills", "projects", "experience", "certifications"]

DYNAMIC_PROJECT_BANK = [
    (
        {"api", "apis", "rest", "restful", "flask", "django", "fastapi", "backend"},
        "REST API & Backend Service",
        [
            "Built backend endpoints with request validation, clear status responses, and modular route handling.",
            "Connected persistent storage and error checks to keep data reads and writes reliable.",
        ],
    ),
    (
        {"sql", "mysql", "postgresql", "sqlite", "data", "analytics", "pandas", "numpy"},
        "Data Processing & SQL Query Pipeline",
        [
            "Processed structured records and ran indexed SQL queries or aggregations to produce clean summaries.",
            "Automated repetitive data-cleaning checks to reduce manual preparation errors.",
        ],
    ),
    (
        {"ocr", "nlp", "machine", "learning", "document", "text"},
        "Document & Text Extraction Workflow",
        [
            "Built a pipeline to extract and organize information from text or document inputs into structured fields.",
            "Refined preprocessing and parsing rules to improve output accuracy across varied inputs.",
        ],
    ),
    (
        {"html", "css", "javascript", "typescript", "react", "frontend", "ui", "web"},
        "Interactive Web Interface & Form Flow",
        [
            "Created responsive web pages and structured user input flows with clear validation and feedback.",
            "Integrated client-side interactions with backend endpoints for smooth end-to-end usability.",
        ],
    ),
    (
        {"testing", "pytest", "unittest", "debugging", "automation"},
        "Automated Testing & Workflow Checker",
        [
            "Wrote automated test cases covering normal inputs, edge cases, and failure paths.",
            "Added structured error handling and logs to speed up root-cause debugging.",
        ],
    ),
    (
        {"docker", "aws", "azure", "gcp", "linux", "git", "github", "ci/cd"},
        "Version-Controlled & Cloud-Deployed App",
        [
            "Managed code changes with Git workflows and configured environment settings for deployment.",
            "Verified application startup, routing, and runtime stability in a hosted environment.",
        ],
    ),
]

JOB_CATALOG = [
    {
        "title": "Junior Python Developer / Computer Vision (Fresher)",
        "company": "ITM Edutech Training",
        "location": "Navi Mumbai / Mumbai",
        "tier": "fresher",
        "posted_days": 1,
        "skills": {"python", "ocr", "nlp", "machine", "learning", "data"},
        "roles": {"python", "developer", "engineer", "ai", "ml"},
        "url": "https://in.indeed.com/jobs?q={role_query}&fromage={fromage}&l={loc_query}",
    },
    {
        "title": "AI & Python Developer Intern",
        "company": "Saina Cloud Software Solutions",
        "location": "Remote / Fresher",
        "tier": "fresher",
        "posted_days": 3,
        "skills": {"python", "nlp", "ocr", "aws", "rest", "api"},
        "roles": {"python", "developer", "intern", "ai", "software"},
        "url": "https://internshala.com/internships/python-internship/",
    },
    {
        "title": "Java & Python Software Engineer",
        "company": "CENTSTONE",
        "location": "Remote",
        "tier": "fresher",
        "posted_days": 5,
        "skills": {"java", "python", "sql", "html", "css", "oop"},
        "roles": {"software", "engineer", "developer", "python", "java"},
        "url": "https://www.naukri.com/python-developer-jobs",
    },
    {
        "title": "Python & Automation Fresher Engineer",
        "company": "Adiras Technologies",
        "location": "Pune / Remote",
        "tier": "fresher",
        "posted_days": 7,
        "skills": {"python", "automation", "testing", "sql", "git"},
        "roles": {"python", "automation", "engineer", "developer", "software"},
        "url": "https://www.naukri.com/python-automation-jobs",
    },
    {
        "title": "Entry-Level Python & SQL Trainee",
        "company": "Navi Mumbai Tech Hiring",
        "location": "Navi Mumbai / Panvel",
        "tier": "fresher",
        "posted_days": 18,
        "skills": {"python", "sql", "html", "css", "data"},
        "roles": {"python", "data", "developer", "engineer", "trainee"},
        "url": "https://www.naukri.com/python-sql-jobs-in-mumbai",
    },
    {
        "title": "Python Developer (0–1 Yr)",
        "company": "Naukri Junior Board",
        "location": "Remote / Navi Mumbai",
        "tier": "junior",
        "posted_days": 2,
        "skills": {"python", "flask", "django", "sql", "rest", "api", "git"},
        "roles": {"python", "developer", "engineer", "backend", "software"},
        "url": "https://www.naukri.com/junior-python-developer-jobs",
    },
    {
        "title": "Junior Python & Backend Developer",
        "company": "Indeed India",
        "location": "Navi Mumbai / Mumbai",
        "tier": "junior",
        "posted_days": 6,
        "skills": {"python", "sql", "flask", "api", "rest", "aws"},
        "roles": {"python", "developer", "backend", "engineer"},
        "url": "https://in.indeed.com/jobs?q={role_query}&fromage={fromage}&l={loc_query}",
    },
    {
        "title": "QA & Python Automation Engineer",
        "company": "LinkedIn Jobs",
        "location": "Mumbai / Remote",
        "tier": "junior",
        "posted_days": 21,
        "skills": {"python", "automation", "testing", "git", "sql"},
        "roles": {"qa", "automation", "engineer", "python", "test"},
        "url": "https://www.linkedin.com/jobs/search/?keywords={role_query}&location={loc_query}&f_TPR={tpr}",
    },
    {
        "title": "Python Backend Developer with Data Engineering",
        "company": "Numeric Technologies India",
        "location": "Mumbai / Remote",
        "tier": "mid",
        "posted_days": 4,
        "skills": {"python", "sql", "pandas", "data", "aws", "rest", "api"},
        "roles": {"python", "backend", "developer", "data", "engineer"},
        "url": "https://www.naukri.com/python-backend-developer-jobs",
    },
    {
        "title": "Python & Automation Engineer (2–4 Yrs Exp.)",
        "company": "Indeed India",
        "location": "Navi Mumbai / Mumbai",
        "tier": "mid",
        "posted_days": 14,
        "skills": {"python", "automation", "sql", "docker", "aws", "testing"},
        "roles": {"python", "automation", "engineer", "software"},
        "url": "https://in.indeed.com/jobs?q={role_query}&fromage={fromage}&l={loc_query}",
    },
    {
        "title": "Senior Python / Cloud Developer",
        "company": "Naukri Cloud Board",
        "location": "Mumbai / Remote",
        "tier": "senior",
        "posted_days": 5,
        "skills": {"python", "aws", "docker", "sql", "microservices", "api"},
        "roles": {"senior", "python", "cloud", "developer", "engineer"},
        "url": "https://www.naukri.com/python-jobs",
    },
    {
        "title": "Senior Python / AI Lead Role",
        "company": "LinkedIn Jobs",
        "location": "Mumbai / Remote",
        "tier": "senior",
        "posted_days": 25,
        "skills": {"python", "machine", "learning", "nlp", "aws", "data"},
        "roles": {"senior", "python", "ai", "lead", "engineer"},
        "url": "https://www.linkedin.com/jobs/search/?keywords={role_query}&location={loc_query}&f_TPR={tpr}",
    },
]


def format_skill_label(term):
    key = term.lower().strip()
    if key in SKILL_DISPLAY:
        return SKILL_DISPLAY[key]
    return " ".join(w.upper() if len(w) <= 3 else w.title() for w in key.split())


def tokenize(text):
    raw = re.findall(r"[a-zA-Z0-9+#./-]{2,}", text.lower())
    cleaned = [w.strip(".,:/-") for w in raw]
    return [
        w for w in cleaned
        if len(w) >= 2 and w not in STOPWORDS and not w.isdigit()
    ]


def is_clean_bigram(a, b):
    if a in STOPWORDS or b in STOPWORDS or len(a) < 2 or len(b) < 2:
        return False
    return (a in SKILL_KEYWORDS) or (b in SKILL_KEYWORDS)


def extract_terms(jd_text, limit=18):
    tokens = tokenize(jd_text)
    unigram_counts = Counter(tokens)

    bigram_counts = Counter()
    for i in range(len(tokens) - 1):
        a, b = tokens[i], tokens[i + 1]
        if is_clean_bigram(a, b):
            bigram_counts[f"{a} {b}"] += 1

    skill_matches = [w for w, _ in unigram_counts.most_common() if w in SKILL_KEYWORDS]
    top_bigrams = [p for p, c in bigram_counts.most_common(6) if c >= 1]
    other_unigrams = [w for w, _ in unigram_counts.most_common(limit) if w not in skill_matches]

    combined = []
    for item in skill_matches + top_bigrams + other_unigrams:
        if item not in combined:
            combined.append(item)
        if len(combined) == limit:
            break
    return combined


def parse_experience_years(years_of_exp):
    raw = (years_of_exp or "").strip()
    match = re.search(r"\d+(?:\.\d+)?", raw)
    if not match:
        return 0.0, "0 Years (Fresher / Entry-Level)"
    val = float(match.group(0))
    if val <= 0:
        return 0.0, "0 Years (Fresher / Entry-Level)"
    if val < 2:
        return val, f"{raw} Years (Junior / Early Career)"
    if val < 5:
        return val, f"{raw} Years (Mid-Level)"
    return val, f"{raw} Years (Senior / Lead)"


def analyze_experience_gaps(resume_text, jd_text, found_sections, years_of_exp=""):
    resume_lower = " ".join(resume_text.lower().split())
    jd_lower = " ".join(jd_text.lower().split())
    exp_num, exp_label = parse_experience_years(years_of_exp)
    gaps = []

    if "experience" not in found_sections:
        if exp_num == 0:
            gaps.append(
                "No Experience heading detected—highlight internships, academic/personal projects, and hands-on deliverables clearly to prove practical readiness."
            )
        else:
            gaps.append(
                "No Experience heading detected—add a clear Experience section listing roles, durations, and core responsibilities."
            )

    req_years = re.findall(r"\b(\d+\+?)\s*(?:-\s*\d+)?\s*(?:years?|yrs?)\b", jd_lower)
    if req_years:
        first_req = re.sub(r"\D", "", req_years[0])
        if first_req and exp_num < float(first_req):
            gaps.append(
                f"Role mentions ~{req_years[0]} years of experience vs. your {exp_label}—experience count is left unchanged; back up your CV with hands-on projects in the required skills."
            )

    has_project_or_work_proof = bool(
        re.search(r"\b(project|projects|intern|internship|built|developed|implemented|automated|analyzed)\b", resume_lower)
    )
    if not has_project_or_work_proof:
        gaps.append(
            "Few concrete project or work execution statements found—show what you actually built, analyzed, or delivered."
        )

    if not gaps:
        gaps.append(f"Your CV structure and {exp_label} align well with the experience expectations of this role.")

    return gaps


def count_projects_in_lines(project_lines, default_count=3):
    non_empty = [l.strip() for l in project_lines if l.strip()]
    if not non_empty:
        return default_count

    bullet_re = re.compile(r"^[-*•▪●]\s+")
    date_token_re = re.compile(
        r"(?:\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[\s/-]+\d{2,4}\b|\b\d{1,2}/\d{2,4}\b)",
        re.IGNORECASE,
    )
    link_or_meta_re = re.compile(
        r"^(?:https?://|www\.|github\.com/|linkedin\.com/|tech\s*stack\s*:|stack\s*:|tools\s*:|languages\s*:)",
        re.IGNORECASE,
    )

    bullet_entries = 0
    saw_bullet = False
    for line in non_empty:
        if bullet_re.match(line):
            saw_bullet = True
        elif saw_bullet and not link_or_meta_re.match(line) and not date_token_re.search(line):
            bullet_entries += 1
            saw_bullet = False
    if bullet_entries >= 1 or saw_bullet:
        count = max(1, min(bullet_entries + (1 if saw_bullet else 0), 6))
        print(f"PROJECT COUNT DEBUG (bullets): {count}")
        return count

    date_matches = sum(1 for line in non_empty if date_token_re.search(line))
    if date_matches >= 1:
        count = max(1, min(date_matches, 6))
        print(f"PROJECT COUNT DEBUG (dates): {count}")
        return count

    headers = 0
    in_body = False
    for line in non_empty:
        if link_or_meta_re.match(line):
            continue
        is_prose = len(line) > 70 or line.endswith(".")
        if not is_prose:
            if headers == 0 or in_body:
                headers += 1
                in_body = False
        else:
            in_body = True

    if headers >= 1:
        count = max(1, min(headers, 6))
        print(f"PROJECT COUNT DEBUG (headers): {count}")
        return count

    print(f"PROJECT COUNT DEBUG (default): {default_count}")
    return default_count


def _split_ai_project_blocks(projects_text):
    lines = [l.rstrip() for l in (projects_text or "").splitlines()]
    bullet_re = re.compile(r"^\s*[-*•▪●]\s+")
    blocks = []
    current = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if not bullet_re.match(stripped):
            if current and any(bullet_re.match(x.strip()) for x in current):
                blocks.append("\n".join(current).strip())
                current = [stripped]
            else:
                current.append(stripped)
        else:
            current.append(stripped)

    if current:
        blocks.append("\n".join(current).strip())

    return blocks


def _trim_to_project_count(projects_text, expected_count):
    blocks = _split_ai_project_blocks(projects_text)
    if not blocks:
        return (projects_text or "").strip()
    return "\n\n".join(blocks[:expected_count])


def _call_gemini_models(prompt, timeout_ms=25000):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    candidate_models = [
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
    ]

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )

    for model_name in candidate_models:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            text = (response.text or "").strip()
            text = re.sub(r"^```[a-zA-Z]*\n|\n```$", "", text).strip()
            if text:
                return text
        except Exception as e:
            print(f"GEMINI ERROR ({model_name}):", repr(e))

    return None


def generate_ai_projects_text(target_role, skills_text, jd_text, years_of_exp="0", count=3):
    prompt = (
        f"Generate exactly {count} realistic software/technical resume project suggestions for a candidate "
        f"targeting '{target_role or 'Software Engineer'}' with {years_of_exp or '0'} years of experience.\n"
        f"Candidate skills/languages: {skills_text or 'Not specified'}\n"
        f"Job description context: {(jd_text or '')[:1200]}\n\n"
        "Rules:\n"
        "- Do NOT invent work experience or company employment.\n"
        "- Format each project strictly as:\n"
        "  <Project Title>   <Tech Stack>\n"
        "  - <Concise action bullet 1>\n"
        "  - <Concise action bullet 2>\n"
        "- Separate projects with one blank line.\n"
        f"- Return ONLY {count} projects with no markdown fences, numbering, or intro."
    )
    return _call_gemini_models(prompt, timeout_ms=25000)


def generate_ai_experience_text(target_role, skills_text, jd_text, years_of_exp="0", existing_exp_text=""):
    prompt = (
        f"Refine and tailor experience bullet points for a candidate with {years_of_exp or '0'} years of experience "
        f"targeting '{target_role or 'Software Engineer'}'.\n"
        f"Candidate skills/languages: {skills_text or 'Not specified'}\n"
        f"Existing experience section context:\n{(existing_exp_text or 'No prior experience text provided')[:1200]}\n"
        f"Job description context: {(jd_text or '')[:1200]}\n\n"
        "Rules:\n"
        "- Do NOT invent company names, job titles, dates, or fabricated metrics/percentages.\n"
        "- Keep any existing role/company/date lines accurate if provided; otherwise write 3 concise action bullets.\n"
        "- Format each bullet strictly starting with '- '.\n"
        "- Output ONLY the tailored lines with no markdown fences or intro."
    )
    return _call_gemini_models(prompt, timeout_ms=25000)


def build_in_place_cv(target_role, resume_text, jd_text, user_inputs_text, missing_keywords, years_of_exp=""):
    clean_role = " ".join(
        w.upper() if w.lower() in {"ai", "ml", "qa", "ui", "ux", "nlp", "ocr"} else w.title()
        for w in (target_role or "Software Engineer").strip().split()
    )
    exp_num, exp_label = parse_experience_years(years_of_exp)

    section_header_re = re.compile(
        r"^(education|projects?|academic projects?|personal projects?|technical skills(?:\s*&\s*certifications)?|skills|experience|work experience|leadership|extracurricular|hobbies)\s*:?\s*$",
        re.IGNORECASE,
    )

    lines = resume_text.splitlines()
    blocks = []
    current_title = None
    current_lines = []

    for line in lines:
        stripped = line.strip()
        if section_header_re.match(stripped):
            blocks.append((current_title, current_lines))
            current_title = stripped
            current_lines = []
        else:
            current_lines.append(line)
    blocks.append((current_title, current_lines))

    target_project_count = 3
    existing_exp_text = ""
    has_exp_section = False
    for title, body_lines in blocks:
        title_clean = (title or "").lower().rstrip(":")
        if title and "project" in title_clean:
            target_project_count = count_projects_in_lines(body_lines, default_count=3)
        elif title and "experience" in title_clean:
            has_exp_section = True
            existing_exp_text = "\n".join(body_lines).strip()

    jd_tokens = set(tokenize(jd_text))
    user_tokens = set(tokenize(user_inputs_text))
    missing_set = {m.lower() for m in missing_keywords}
    combined_skills = jd_tokens | user_tokens | missing_set

    langs = []
    for lang in ["python", "sql", "java", "javascript", "typescript", "html", "css", "c++"]:
        if lang in combined_skills or lang in {"python", "sql", "html"}:
            label = format_skill_label(lang)
            if label not in langs:
                langs.append(label)
        if len(langs) == 4:
            break

    tools = []
    for tool in ["flask", "django", "fastapi", "rest", "apis", "mysql", "postgresql", "git", "github", "docker", "aws", "pytest", "ocr", "nlp", "pandas"]:
        if tool in combined_skills:
            label = format_skill_label(tool)
            if label not in tools:
                tools.append(label)
        if len(tools) == 5:
            break
    if not tools:
        tools = ["Git", "GitHub", "REST APIs", "AWS"]

    ai_skills_summary = user_inputs_text.strip() or ", ".join(langs + tools)
    ai_projects = generate_ai_projects_text(
        target_role=clean_role,
        skills_text=ai_skills_summary,
        jd_text=jd_text,
        years_of_exp=years_of_exp,
        count=target_project_count,
    )

    tailored_notes = []
    if ai_projects:
        new_projects_body = _trim_to_project_count(ai_projects, target_project_count)
        project_count = target_project_count
        tailored_notes.append(f"{project_count} AI-tailored projects (via Gemini)")
    else:
        replacement_projects = []
        for trigger_terms, base_title, bullets in DYNAMIC_PROJECT_BANK:
            matched = [t for t in sorted(trigger_terms) if t in combined_skills]
            if matched:
                stack_items = [format_skill_label(t) for t in matched[:3]]
                if "Python" not in stack_items and "python" in combined_skills:
                    stack_items.insert(0, "Python")
                stack_text = ", ".join(stack_items[:4])
                block = [f"{base_title}   {stack_text}"] + [f"- {b}" for b in bullets]
                replacement_projects.append("\n".join(block))
            if len(replacement_projects) == target_project_count:
                break

        extra_skill_pool = [format_skill_label(s) for s in (list(user_tokens & SKILL_KEYWORDS) + list(jd_tokens & SKILL_KEYWORDS))]
        dedup_extra = []
        for item in extra_skill_pool:
            if item not in dedup_extra:
                dedup_extra.append(item)

        while len(replacement_projects) < target_project_count:
            idx = len(replacement_projects) + 1
            picked_skills = dedup_extra[(idx - 1) * 2 : (idx - 1) * 2 + 2]
            if not picked_skills:
                picked_skills = (langs[:1] + tools[:1]) or ["Python", "Git"]
            stack_str = ", ".join(dict.fromkeys(["Python"] + picked_skills)) if "python" in combined_skills else ", ".join(picked_skills)
            replacement_projects.append("\n".join([
                f"{clean_role} Project {idx}   {stack_str}",
                f"- Developed a {clean_role.lower()} solution applying {', '.join(picked_skills)} to solve role-specific data and workflow tasks.",
                "- Validated outputs and refined edge-case handling to ensure dependable execution.",
            ]))

        new_projects_body = "\n\n".join(replacement_projects)
        project_count = len(replacement_projects)
        tailored_notes.append(f"{project_count} role & JD-matched projects (local template fallback)")

    ai_experience = None
    if exp_num > 0 or has_exp_section:
        ai_experience = generate_ai_experience_text(
            target_role=clean_role,
            skills_text=ai_skills_summary,
            jd_text=jd_text,
            years_of_exp=years_of_exp,
            existing_exp_text=existing_exp_text,
        )
        if ai_experience:
            tailored_notes.append("tailored Experience bullets (via Gemini)")

    output_lines = []
    for title, body_lines in blocks:
        if title is not None:
            if output_lines and output_lines[-1].strip() != "":
                output_lines.append("")
            output_lines.append(title)

        title_low = (title or "").lower().rstrip(":")
        if title and "project" in title_low:
            output_lines.append("")
            output_lines.append(new_projects_body)
        elif title and "experience" in title_low and ai_experience:
            non_bullet_headers = [
                l for l in body_lines
                if l.strip() and not re.match(r"^\s*[-*•▪●]\s+", l)
            ]
            output_lines.extend(non_bullet_headers)
            output_lines.append(ai_experience)
        elif title and "skill" in title_low:
            for b_line in body_lines:
                if re.match(r"^\s*languages\s*:", b_line, re.IGNORECASE):
                    output_lines.append(f"Languages: {', '.join(langs)}")
                elif re.match(r"^\s*tools\s*:", b_line, re.IGNORECASE):
                    output_lines.append(f"Tools: {', '.join(tools)}")
                else:
                    output_lines.append(b_line)
        else:
            output_lines.extend(body_lines)

    merged_cv_text = "\n".join(output_lines).strip()

    return {
        "merged_cv_text": merged_cv_text,
        "project_count": project_count,
        "note": (
            f"Generated {', '.join(tailored_notes)}, updated Languages & Tools, and kept {exp_label} intact."
        ),
    }


def _normalize_timeframe(posted_within):
    val = (posted_within or "7d").strip().lower()
    if val in {"24h", "1d", "24 hours", "last 24 hours", "day"}:
        return "24h", 1, "Last 24 Hours", 1, "r86400"
    if val in {"30d", "1m", "1 month", "last 1 month", "month"}:
        return "30d", 30, "Last 1 Month", 30, "r2592000"
    return "7d", 7, "Last 1 Week", 7, "r604800"


def _parse_days_ago(iso_str, fallback_days):
    if not iso_str:
        return fallback_days
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        delta = datetime.now(timezone.utc) - dt.astimezone(timezone.utc)
        return max(1, delta.days)
    except Exception:
        return fallback_days


def _fetch_live_adzuna_jobs(role, location_pref, max_days, results_per_page=16):
    app_id = os.environ.get("ADZUNA_APP_ID", "").strip()
    app_key = os.environ.get("ADZUNA_APP_KEY", "").strip()
    if not app_id or not app_key:
        return []

    clean_loc = (location_pref or "Mumbai").split("/")[0].strip()
    params = {
        "app_id": app_id,
        "app_key": app_key,
        "what": role or "Python Developer",
        "where": clean_loc,
        "max_days_old": max(1, int(max_days)),
        "results_per_page": max(1, min(int(results_per_page), 20)),
        "content-type": "application/json",
    }
    api_url = f"https://api.adzuna.com/v1/api/jobs/in/search/1?{urlencode(params)}"

    try:
        req = Request(api_url, headers={"User-Agent": "RoleFitCV/1.0"})
        with urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print("LIVE JOB FETCH ERROR:", repr(e))
        return []

    live_items = []
    for raw in payload.get("results") or []:
        job_url = (raw.get("redirect_url") or "").strip()
        title = (raw.get("title") or "").strip()
        if not title or not job_url:
            continue

        company = ((raw.get("company") or {}).get("display_name") or "Hiring Company").strip()
        loc_display = ((raw.get("location") or {}).get("display_name") or clean_loc).strip()
        desc = (raw.get("description") or "").lower()
        combined_job_text = f"{title.lower()} {desc}"
        posted_days = _parse_days_ago(raw.get("created"), max_days)

        matched_skill_keys = {
            kw for kw in SKILL_KEYWORDS
            if re.search(rf"\b{re.escape(kw)}\b", combined_job_text)
        }
        role_hits = set(tokenize(title))

        live_items.append({
            "title": title,
            "company": company,
            "location": loc_display,
            "posted_days": posted_days,
            "skills": matched_skill_keys,
            "roles": role_hits,
            "url": job_url,
            "is_live": True,
        })

    return live_items


def build_cv_job_matches(
    resume_text,
    user_inputs_text,
    target_role,
    years_of_exp="",
    location_pref="",
    posted_within="7d",
    page=1,
    per_page=4,
):
    combined_text = f"{resume_text or ''} {user_inputs_text or ''}".lower()
    candidate_tokens = set(tokenize(combined_text))
    role = (target_role or "Python Developer").strip()
    role_tokens = set(tokenize(role))
    exp_num, exp_label = parse_experience_years(years_of_exp)

    detected_skills = []
    detected_skill_keys = set()
    for kw in [
        "python", "sql", "html", "css", "ocr", "nlp", "aws", "java",
        "flask", "django", "react", "data", "automation", "testing", "git",
        "javascript", "docker", "pandas", "machine", "learning"
    ]:
        if re.search(rf"\b{re.escape(kw)}\b", combined_text):
            detected_skill_keys.add(kw)
            label = format_skill_label(kw)
            if label not in detected_skills:
                detected_skills.append(label)

    tf_key, max_days, tf_label, fromage, tpr = _normalize_timeframe(posted_within)
    pref_loc = (location_pref or "Navi Mumbai / Mumbai").strip()
    pref_loc_low = pref_loc.lower()
    role_query = quote_plus(role)
    loc_query = quote_plus(pref_loc)

    if exp_num == 0:
        tier_key = "fresher"
        exp_filter_note = "Fresher / 0–1 Yrs"
    elif exp_num < 2:
        tier_key = "junior"
        exp_filter_note = "Junior / 0–2 Yrs"
    elif exp_num < 5:
        tier_key = "mid"
        exp_filter_note = "Mid-Level / 2–5 Yrs"
    else:
        tier_key = "senior"
        exp_filter_note = "Senior / 5+ Yrs"

    live_jobs = _fetch_live_adzuna_jobs(
        role=role,
        location_pref=pref_loc,
        max_days=max_days,
        results_per_page=16,
    )
    source_catalog = live_jobs if live_jobs else JOB_CATALOG

    scored_jobs = []
    for item in source_catalog:
        if item["posted_days"] > max_days:
            continue

        same_tier = item.get("tier") == tier_key if "tier" in item else True
        tier_bonus = 25 if same_tier else 0
        matched_skill_keys = sorted(item["skills"] & (detected_skill_keys | candidate_tokens))
        skill_score = min(len(matched_skill_keys) * 12, 45)
        role_hits = len(item["roles"] & (role_tokens | candidate_tokens))
        role_score = min(role_hits * 10, 20)

        loc_low = item["location"].lower()
        loc_bonus = 0
        if pref_loc_low and (
            pref_loc_low in loc_low
            or any(part in loc_low for part in pref_loc_low.replace("/", " ").split() if len(part) >= 3)
        ):
            loc_bonus = 10
        elif "remote" in loc_low:
            loc_bonus = 5

        raw_score = tier_bonus + skill_score + role_score + loc_bonus
        match_percent = max(45, min(98, raw_score))
        matched_labels = [format_skill_label(k) for k in matched_skill_keys[:4]]
        match_summary = f"Matched: {', '.join(matched_labels)}" if matched_labels else f"Role: {role}"

        if item.get("is_live"):
            age_label = "Today / Last 24h" if item["posted_days"] <= 1 else f"{item['posted_days']}d ago"
            posted_text = f"Live • {age_label}"
        else:
            posted_text = "Today / Last 24h" if item["posted_days"] <= 1 else f"{item['posted_days']}d ago"

        raw_url = item.get("url") or item.get("url_template") or ""
        resolved_url = raw_url.format(
            role_query=role_query,
            loc_query=loc_query,
            fromage=fromage,
            tpr=tpr,
        )

        scored_jobs.append({
            "title": item["title"],
            "meta": f"{item['company']} • {item['location']} • {posted_text} • {match_percent}% match ({match_summary})",
            "url": resolved_url,
            "match_percent": match_percent,
            "matched_skills": matched_labels,
            "posted_days": item["posted_days"],
            "_sort_key": (same_tier, raw_score, -item["posted_days"]),
        })

    scored_jobs.sort(key=lambda j: j["_sort_key"], reverse=True)

    safe_per_page = max(1, int(per_page or 4))
    total_jobs = len(scored_jobs)
    total_pages = max(1, (total_jobs + safe_per_page - 1) // safe_per_page)
    safe_page = max(1, min(int(page or 1), total_pages))

    start_idx = (safe_page - 1) * safe_per_page
    end_idx = start_idx + safe_per_page
    page_jobs = [
        {k: v for k, v in j.items() if not k.startswith("_")}
        for j in scored_jobs[start_idx:end_idx]
    ]

    return {
        "years_of_exp": exp_label,
        "experience_tier": exp_filter_note,
        "location_preference": pref_loc,
        "posted_within": tf_key,
        "time_filter": tf_label,
        "is_live_feed": bool(live_jobs),
        "detected_skills": detected_skills,
        "page": safe_page,
        "per_page": safe_per_page,
        "total_jobs": total_jobs,
        "total_pages": total_pages,
        "has_next": safe_page < total_pages,
        "has_prev": safe_page > 1,
        "matched_jobs": page_jobs,
    }


def evaluate_ats(
    resume_text,
    jd_text,
    user_inputs_text="",
    target_role="",
    years_of_exp="0",
    location_pref="",
    posted_within="7d",
    page=1,
    per_page=4,
):
    resume_lower = " ".join(resume_text.lower().split())
    resume_tokens = set(tokenize(resume_text))
    terms = extract_terms(jd_text)

    matched = []
    missing = []
    for term in terms:
        if (" " in term and term in resume_lower) or (term in resume_tokens):
            matched.append(term)
        else:
            missing.append(term)

    keyword_score = (len(matched) / len(terms)) * 65 if terms else 0

    found_sections = [s for s in SECTIONS if re.search(rf"\b{s}\b", resume_lower)]
    section_score = (len(found_sections) / len(SECTIONS)) * 15

    has_email = bool(re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", resume_text))
    has_phone = bool(re.search(r"(\+?\d[\d\s-]{8,}\d)", resume_text))
    has_link = "github.com" in resume_lower or "linkedin.com" in resume_lower
    contact_score = (sum([has_email, has_phone, has_link]) / 3) * 10

    found_verbs = [v for v in ACTION_VERBS if re.search(rf"\b{v}\b", resume_lower)]
    verb_score = min(len(found_verbs), 5) * 2

    total_score = round(min(100, keyword_score + section_score + contact_score + verb_score))

    experience_gaps = analyze_experience_gaps(
        resume_text=resume_text,
        jd_text=jd_text,
        found_sections=found_sections,
        years_of_exp=years_of_exp,
    )

    merged_cv = build_in_place_cv(
        target_role=target_role,
        resume_text=resume_text,
        jd_text=jd_text,
        user_inputs_text=user_inputs_text,
        missing_keywords=missing,
        years_of_exp=years_of_exp,
    )

    job_matches = build_cv_job_matches(
        resume_text=resume_text,
        user_inputs_text=user_inputs_text,
        target_role=target_role,
        years_of_exp=years_of_exp,
        location_pref=location_pref,
        posted_within=posted_within,
        page=page,
        per_page=per_page,
    )

    return {
        "score": total_score,
        "matched_keywords": matched,
        "missing_keywords": missing,
        "matched_count": len(matched),
        "total_keywords": len(terms),
        "found_sections": found_sections,
        "has_email": has_email,
        "has_phone": has_phone,
        "has_link": has_link,
        "experience_gaps": experience_gaps,
        "merged_cv": merged_cv,
        "job_matches": job_matches,
    }