import uvicorn

from app.config import Settings


def main() -> None:
    settings = Settings.from_env()
    print(f"Stride -> http://{settings.host}:{settings.port}  (database: {settings.db_path})")
    uvicorn.run("app.main:app", host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
