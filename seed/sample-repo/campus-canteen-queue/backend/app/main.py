from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import auth, realtime
from app.db import Base, engine
from app.queue import routes as queue_routes


def create_app() -> FastAPI:
    app = FastAPI(title="campus-canteen-queue")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(queue_routes.router)
    app.include_router(realtime.router)
    app.include_router(auth.router)

    @app.on_event("startup")
    def create_tables() -> None:
        Base.metadata.create_all(engine)

    return app


app = create_app()
