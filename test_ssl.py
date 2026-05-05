import aiohttp
import asyncio
import ssl

async def main():
    try:
        ctx = ssl.create_default_context()
        ctx.set_ciphers('DEFAULT:@SECLEVEL=0')
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        
        async with aiohttp.ClientSession() as s:
            async with s.get('https://muasamcong.mpi.gov.vn/o/egp-portal-contractor-selection-v2/services/contractor/selection/download/file?fileId=c162c59e-760e-4080-8e7a-fc039a470439', ssl=ctx) as r:
                print("Status:", r.status)
                print("Headers:", dict(r.headers))
                print("Body:", (await r.read())[:100])
    except Exception as e:
        print("Error:", type(e), e)

asyncio.run(main())
