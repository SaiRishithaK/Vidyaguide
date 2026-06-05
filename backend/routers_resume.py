from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from . import models
from .security import get_current_user


router = APIRouter(prefix="/resume", tags=["resume"])


class ResumeAnalysisRequest(BaseModel):
    resume_text: str
    target_role: str | None = None


class SkillGap(BaseModel):
    skill: str
    level: str
    priority: int


class ResumeAnalysisResponse(BaseModel):
    summary: str
    strengths: list[str]
    weaknesses: list[str]
    missing_skills: list[SkillGap]
    recommendations: list[str]


def _local_resume_analysis(resume_text: str, target_role: str | None) -> dict:
    """Comprehensive local keyword-based resume analysis covering many domains.

    This function intentionally avoids any external API calls and attempts to
    infer strengths, weaknesses, missing skills and recommendations by
    matching domain-specific keywords against the provided resume text.
    """
    text = (resume_text or "").strip()
    lower = text.lower()

    # Domain -> keywords/skills
    DOMAIN_SKILLS = {
        "backend": [
            "python", "django", "flask", "java", "spring", "node", "go", "sql", "postgres", "mysql", "api", "rest", "graphql", "c#", "dotnet", "php", "ruby", "rails",
            "microservices", "orm", "entity framework", "hibernate", "mongodb", "redis", "elasticsearch", "rabbitmq", "kafka"
        ],
        "frontend": [
            "javascript", "typescript", "react", "vue", "angular", "css", "html", "webpack", "vite", "svelte", "next.js", "nuxt", "tailwind", "sass", "less", "responsive design"
        ],
        "data_science": [
            "python", "pandas", "numpy", "scikit-learn", "tensorflow", "pytorch", "machine learning", "nlp", "data analysis", "r", "matlab", "statistics", "data visualization", "seaborn", "matplotlib", "keras"
        ],
        "devops": [
            "docker", "kubernetes", "ci/cd", "jenkins", "github actions", "gitlab ci", "circleci", "terraform", "ansible", "helm", "aws", "gcp", "azure", "cloudflare", "prometheus", "grafana", "logstash", "elk", "splunk"
        ],
        "mobile": [
            "android", "ios", "react native", "flutter", "swift", "kotlin", "objective-c", "xcode", "android studio"
        ],
        "qa": [
            "testing", "selenium", "cypress", "pytest", "unittest", "automation testing", "e2e", "load testing", "performance testing", "jmeter"
        ],
        "security": [
            "security", "vulnerability", "penetration", "encryption", "owasp", "authentication", "authorization", "ssl", "tls", "firewall", "siem", "cissp", "security audit"
        ],
        "product": [
            "product", "roadmap", "requirements", "stakeholders", "user research", "product management", "agile", "scrum", "kanban", "user stories", "jira"
        ],
        "design": [
            "ux", "ui", "wireframe", "figma", "sketch", "prototyping", "user research", "adobe xd", "illustrator", "photoshop"
        ],
        "mlops": [
            "mlops", "model deployment", "kubeflow", "seldon", "mlflow", "airflow", "docker", "kubernetes", "sagemaker", "algorithm tuning"
        ],
        "database_admin": [
            "database", "administration", "dbaa", "backup", "restore", "oracle", "sql server", "performance tuning", "indexing", "data warehousing", "etl"
        ],
        "cloud_architecture": [
            "cloud", "architecture", "aws architecture", "azure architecture", "gcp architecture", "scalability", "high availability", "redundancy", "disaster recovery"
        ],
    }

    # Flatten known skills list for missing skills computation
    all_known_skills = []
    for skills in DOMAIN_SKILLS.values():
        all_known_skills.extend(skills)

    present_skills = sorted({s for s in all_known_skills if s in lower})

    # Detect candidate domains by presence of domain-specific keywords
    domain_scores = {}
    for domain, keywords in DOMAIN_SKILLS.items():
        score = sum(1 for k in keywords if k in lower)
        if score:
            domain_scores[domain] = score

    detected_domains = sorted(domain_scores, key=lambda d: -domain_scores[d])

    # Build summary
    summary = "".join(text.split('.')[:1]).strip()[:300] if text else ""

    # Strengths: map of short human-friendly strengths
    strengths = []
    if any(w in lower for w in ["lead", "led", "managed", "mentored"]):
        strengths.append("Leadership or mentoring experience")
    if any(w in lower for w in ["architect", "designed", "designed and implemented", "architected"]):
        strengths.append("Design and architecture experience")
    if any(w in lower for w in ["performance", "scalab", "optimized", "reduced latency", "improved performance"]):
        strengths.append("Performance optimization experience")
    if any(w in lower for w in ["testing", "e2e", "automation", "pytest", "selenium"]):
        strengths.append("Testing and automation skills")
    if any(w in lower for w in ["docker", "kubernetes", "ci/cd", "terraform"]):
        strengths.append("DevOps and deployment experience")
    # domain-driven strengths
    for domain in detected_domains[:3]:
        strengths.append(f"Experience in {domain.replace('_', ' ')}")

    # Weaknesses: inferred from absence of common resume sections
    weaknesses = []
    if "project" not in lower and "portfolio" not in lower:
        weaknesses.append("Few or no projects described")
    if not any(w in lower for w in ["metric", "%", "increased", "decreased", "reduced", "improved"]):
        weaknesses.append("Lacks quantifiable achievements or metrics")
    if not any(w in lower for w in ["certificate", "certification", "licensed"]):
        weaknesses.append("No certifications listed")
    if len(text.split()) < 50:
        weaknesses.append("Resume is brief; consider adding more details")

    # If no strengths detected, add generic quality-based strength
    if not strengths:
        if len(text.split()) > 120:
            strengths.append("Comprehensive resume content")
        else:
            strengths.append("Clear professional summary; expand with projects and metrics")

    # Missing skills: suggest top skills not present, prioritize by detected domains
    missing_skills = []
    prioritized_skills = []
    for domain in detected_domains:
        for s in DOMAIN_SKILLS.get(domain, []):
            if s not in present_skills and s not in prioritized_skills:
                prioritized_skills.append(s)

    # If no domain detected, suggest general tech skills
    if not prioritized_skills:
        for s in ["python", "javascript", "sql", "docker", "aws", "react"]:
            if s not in present_skills:
                prioritized_skills.append(s)

    for idx, skill in enumerate(prioritized_skills[:8], start=1):
        missing_skills.append({"skill": skill, "level": "beginner", "priority": idx})

    # Recommendations
    recommendations = []
    if "project" not in lower:
        recommendations.append("Add 2-3 detailed projects describing technologies and outcomes")
    recommendations.append("Add quantifiable metrics to achievements (percentages, numbers)")
    recommendations.append("List key technologies used per role and level of expertise")
    if detected_domains:
        recommendations.append(f"Emphasize experiences relevant to: {', '.join(detected_domains[:3]).replace('_', ' ')}")
    recommendations = recommendations[:5]

    return {
        "summary": summary,
        "strengths": strengths[:5],
        "weaknesses": weaknesses[:5],
        "missing_skills": missing_skills,
        "recommendations": recommendations,
    }


@router.post("/analyze", response_model=ResumeAnalysisResponse)
async def analyze_resume(
    payload: ResumeAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Analyze resume using OpenAI API for intelligent insights."""
    
    data = _local_resume_analysis(payload.resume_text, payload.target_role)
    
    # Persist snapshot to local DB
    analysis_row = models.ResumeAnalysis(
        user_id=current_user.id,
        resume_text=payload.resume_text,
        target_role=payload.target_role,
        summary=data["summary"],
        strengths="||".join(data.get("strengths", [])),
        weaknesses="||".join(data.get("weaknesses", [])),
        missing_skills="||".join([s["skill"] if isinstance(s, dict) else str(s) for s in data.get("missing_skills", [])]),
        recommendations="||".join(data.get("recommendations", [])),
    )
    db.add(analysis_row)
    db.commit()

    return ResumeAnalysisResponse(
        summary=data.get("summary", ""),
        strengths=data.get("strengths", []),
        weaknesses=data.get("weaknesses", []),
        missing_skills=[SkillGap(**s) if isinstance(s, dict) else SkillGap(skill=str(s), level="beginner", priority=1) for s in data.get("missing_skills", [])],
        recommendations=data.get("recommendations", []),
    )

