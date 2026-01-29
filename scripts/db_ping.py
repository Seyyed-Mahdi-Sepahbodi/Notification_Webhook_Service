import asyncio
from sqlalchemy import text
from app.db.session import engine

async def main():
    async with engine.connect() as conn:
        res = await conn.execute(text("SELECT 1"))
        print(res.scalar())

if __name__ == "__main__":
    asyncio.run(main())
