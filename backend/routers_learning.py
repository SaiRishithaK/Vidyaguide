from typing import Any

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .config import settings


router = APIRouter(prefix="/learning", tags=["learning"])


class LearningRequest(BaseModel):
    skills: list[str]
    target_role: str | None = None


class LearningResource(BaseModel):
    title: str
    url: str
    platform: str
    thumbnail: str | None = None


class LearningResponse(BaseModel):
    youtube: list[LearningResource]
    articles: list[LearningResource]
    visuals: list[LearningResource]
    courses: list[LearningResource]  # additional platform suggestions


async def _get_youtube_resources(skills: list[str], target_role: str | None = None) -> list[LearningResource]:
    if not settings.YOUTUBE_API_KEY:
        print("❌ YOUTUBE KEY MISSING")
        return []

    resources: list[LearningResource] = []

    async with httpx.AsyncClient(timeout=30) as client:
        for skill in skills[:3]:  # limit to top 3 skills

            query = f"{skill} tutorial for beginners"

            if target_role:
                query = f"{skill} for {target_role} interview preparation"

            params = {
                "part": "snippet",
                "q": query,
                "type": "video",
                "maxResults": 3,
                "videoEmbeddable": "true",
                "key": settings.YOUTUBE_API_KEY,
            }

            resp = await client.get(
                "https://www.googleapis.com/youtube/v3/search",
                params=params,
            )

            if resp.status_code != 200:
                print("YouTube error:", resp.text)
                continue

            data = resp.json()

            for item in data.get("items", []):
                vid = item["id"]["videoId"]
                snippet = item["snippet"]

                resources.append(
                    LearningResource(
                        title=snippet["title"],
                        url=f"https://www.youtube.com/watch?v={vid}",
                        platform="YouTube",
                        thumbnail=snippet["thumbnails"]["high"]["url"],
                    )
                )

    return resources


async def _get_news_resources(skills: list[str], target_role: str | None) -> list[LearningResource]:
    if not settings.NEWS_API_KEY:
        return [LearningResource(title="News API key not configured", url="", platform="Articles")]
    query = " OR ".join(skills[:5])
    if target_role:
        query += f" OR {target_role}"
    if not query:
        query = "career skills"
    params = {"q": query, "pageSize": 6, "apiKey": settings.NEWS_API_KEY}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get("https://newsapi.org/v2/everything", params=params)
    if resp.status_code != 200:
        return [LearningResource(title="Article request failed", url="", platform="Articles")]
    data = resp.json()
    resources: list[LearningResource] = []
    for a in data.get("articles", []):
        resources.append(
            LearningResource(
                title=a["title"],
                url=a["url"],
                platform=a.get("source", {}).get("name", "News"),
                thumbnail=a.get("urlToImage"),
            )
        )
    return resources


async def _get_pexels_visuals(skills: list[str], target_role: str | None) -> list[LearningResource]:
    if not settings.PEXELS_API_KEY:
        return [LearningResource(title="Pexels API key not configured", url="", platform="Visuals")]
    # choose a thumbnail query based on first skill or role
    query = target_role or (skills[0] if skills else "career")
    headers = {"Authorization": settings.PEXELS_API_KEY}
    params = {"query": query, "per_page": 6}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get("https://api.pexels.com/v1/search", headers=headers, params=params)
    if resp.status_code != 200:
        return [LearningResource(title="Visual request failed", url="", platform="Visuals")]
    data = resp.json()
    visuals: list[LearningResource] = []
    for p in data.get("photos", []):
        visuals.append(
            LearningResource(
                title=p.get("alt") or query,
                url=p["url"],
                platform="Pexels",
                thumbnail=p.get("src", {}).get("medium"),
            )
        )
    return visuals


# simple in-memory cache: key is (tuple(skills), target_role)
_learning_cache: dict[tuple, tuple[LearningResponse, float]] = {}

CACHE_TTL = 600  # seconds

async def _get_course_resources(skills: list[str], target_role: str | None) -> list[LearningResource]:
    # stubbed "other platforms" suggestions; could later call real APIs
    courses: list[LearningResource] = []
    for skill in skills[:3]:
        courses.append(
            LearningResource(
                title=f"{skill.capitalize()} Mastery on Coursera",
                url=f"https://www.coursera.org/search?query={skill}",
                platform="Coursera",
                thumbnail=None,
            )
        )
    if target_role:
        courses.append(
            LearningResource(
                title=f"{target_role} Bootcamp on Udemy",
                url=f"https://www.udemy.com/courses/search/?q={target_role}",
                platform="Udemy",
                thumbnail=None,
            )
        )
    return courses

@router.post("/resources", response_model=LearningResponse)
async def get_learning_resources(payload: LearningRequest):
    # debug print settings from within request
    print("[learning endpoint] settings YOUTUBE_API_KEY=", repr(settings.YOUTUBE_API_KEY))
    print("[learning endpoint] settings NEWS_API_KEY=", repr(settings.NEWS_API_KEY))
    # clear cache for diagnostic purposes
    _learning_cache.clear()
    key = (tuple(payload.skills), payload.target_role)
    now = __import__("time").time()
    if key in _learning_cache:
        print("[learning endpoint] cache hit")
        resp, ts = _learning_cache[key]
        if now - ts < CACHE_TTL:
            return resp
    youtube = await _get_youtube_resources(payload.skills, payload.target_role)
    articles = await _get_news_resources(payload.skills, payload.target_role)
    visuals = await _get_pexels_visuals(payload.skills, payload.target_role)
    courses = await _get_course_resources(payload.skills, payload.target_role)
    result = LearningResponse(youtube=youtube, articles=articles, visuals=visuals, courses=courses)
    _learning_cache[key] = (result, now)
    return result

