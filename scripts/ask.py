import asyncio
import json
import os
import sys

from app.agent import ask


async def main():
    result = await ask(sys.argv[1], "Europe/Kyiv", os.environ["TEST_JWT"])
    print(json.dumps(result, indent=2, ensure_ascii=False))


asyncio.run(main())