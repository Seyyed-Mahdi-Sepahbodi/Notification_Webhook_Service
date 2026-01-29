from fastapi import FastAPI, Request

app = FastAPI()

@app.post("/hook")
async def hook(req: Request):
    payload = await req.json()
    return {"received": True, "payload": payload}
