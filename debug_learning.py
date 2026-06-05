import asyncio
from backend.routers_learning import _get_youtube_resources
from backend.config import settings

print('YOUTUBE KEY:', settings.YOUTUBE_API_KEY)
res = asyncio.run(_get_youtube_resources(['python','sql'], 'backend developer'))
print('RESULT', res)
