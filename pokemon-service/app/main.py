from fastapi import FastAPI

app = FastAPI(title="Pokémon Service")


@app.get("/health/live", tags=["Health"])
def liveness() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/health/ready", tags=["Health"])
def readiness() -> dict[str, str]:
    return {"status": "ready"}
