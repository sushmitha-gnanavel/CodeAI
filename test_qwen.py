import asyncio
from app.ai.qwen_client import QwenClient
async def main():
    client = QwenClient()
    result = await client.generate(
        "Write a Python function that adds two numbers.",
        {},
    )
    print(result)
asyncio.run(main())
