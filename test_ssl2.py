import aiohttp
import asyncio

async def main():
    try:
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=False)) as s:
            async with s.get('https://muasamcong.mpi.gov.vn', headers={'User-Agent': 'Mozilla'}) as r:
                print("Status:", r.status)
    except Exception as e:
        print("Error:", type(e), e)

asyncio.run(main())
