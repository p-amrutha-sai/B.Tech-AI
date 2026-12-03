"""Web application entrypoint for the Dynamic Recommendation Platform."""
import os
import uvicorn


def main() -> None:
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    print(f"Starting Dynamic Recommendation Platform at http://{host}:{port}", flush=True)
    uvicorn.run("recsys.api:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
