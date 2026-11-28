from fastapi import FastAPI

app = FastAPI(title="edu-agent-ai")


@app.get("/ai/health")
def health():
    return {"status": "ok"}
