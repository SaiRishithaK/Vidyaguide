import asyncio
import httpx
from backend.config import settings

async def test():
    key = settings.YOUTUBE_API_KEY
    print('using key', key)
    query = 'python tutorial'
    params = {
        "part": "snippet",
        "q": query,
        "type": "video",
        "maxResults": 6,
        "key": key,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get("https://www.googleapis.com/youtube/v3/search", params=params)
    print('status', resp.status_code)
    print(resp.text[:1000])

asyncio.run(test())
