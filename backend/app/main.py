from fastapi import FastAPI

app = FastAPI(title="GetIn API")


@app.get("/health")
def health():
    return {"status": "ok"}
