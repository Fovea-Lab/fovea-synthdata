"""HTTP access to the generator catalog, designs, and local dataset runs."""

from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

import uvicorn
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from synthdata import __version__, sdk
from synthdata.service import QueueFull, RunNotReady, RunService, preview_png, validate


class DesignRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    design: dict[str, Any]


class GenerationRequest(DesignRequest):
    writer: str | None = None


class ExtensionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_frames: int = Field(strict=True, ge=1)


class ExtensionInfo(BaseModel):
    frames: int
    fps: float


class RunProgress(BaseModel):
    completed: int
    total: int


class Job(BaseModel):
    id: str
    status: Literal["queued", "running", "pausing", "paused", "cancelling", "cancelled", "failed", "succeeded"]
    artifacts: list[str] | None = None
    error: str | None = None
    progress: RunProgress | None = None
    extension: ExtensionInfo | None = None


def _web_directory() -> Path:
    package = Path(__file__).resolve().parent
    if package.parent.name == "src" and (package.parent.parent / "web/package.json").is_file():
        return package.parent.parent / "web/dist"
    return package / "web_dist"


def create_app(root: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        service = RunService(root)
        app.state.runs = service
        try:
            yield
        finally:
            service.close()

    app = FastAPI(title="Fovea Lab Synthetic Data", version=__version__, lifespan=lifespan)

    def error_handler(code: int):
        def handle(request: Request, exc: Exception) -> JSONResponse:
            return JSONResponse({"detail": str(exc)}, status_code=code)
        return handle

    for error, code in ((KeyError, 404), (ValueError, 422), (ImportError, 503),
                        (RunNotReady, 409), (QueueFull, 429)):
        app.add_exception_handler(error, error_handler(code))

    @app.get("/catalog")
    def catalog(q: str = "", application: str = "", tag: str = "") -> list[sdk.GeneratorSummary]:
        """Search generator metadata by text, application and tag. Filters combine."""
        return sdk.catalog(q=q, application=application, tag=tag)

    @app.get("/generators")
    def generators() -> list[str]:
        """List the registered generator names."""
        return sdk.list_generators()

    @app.get("/generators/{name}")
    def describe(name: str) -> dict:
        """Return settings schema, available presets, writers and operations."""
        return sdk.describe_generator(name)

    @app.get("/generators/{name}/presets/{preset}")
    def preset_design(name: str, preset: str) -> dict:
        """Return an editable starter design."""
        return sdk.load_preset(f"{name}/{preset}")

    @app.post("/validate")
    def validate_design(payload: DesignRequest) -> dict:
        """Validate the design and return its settings with defaults applied."""
        return validate(payload.design)

    @app.post("/preview", response_class=Response, responses={200: {"content": {"image/png": {}}}})
    def preview_design(payload: DesignRequest) -> Response:
        """Render a PNG contact sheet."""
        return Response(preview_png(payload.design), media_type="image/png")

    @app.post("/preview/animation", response_class=Response, responses={200: {"content": {"image/gif": {}}}})
    def preview_animation(payload: DesignRequest) -> Response:
        """Render an animated GIF for a generator with the animation capability."""
        return Response(sdk.preview_animation(payload.design), media_type="image/gif")

    @app.post("/runs", status_code=202, response_model=Job, response_model_exclude_none=True)
    def generate(payload: GenerationRequest, request: Request) -> dict:
        """Queue a dataset and return its run ID."""
        return request.app.state.runs.submit(payload.design, payload.writer)

    @app.post("/runs/{run_id}/extend", status_code=202, response_model=Job, response_model_exclude_none=True)
    def extend_hologram(run_id: str, payload: ExtensionRequest, request: Request) -> dict:
        """Return the child hologram run for a requested total frame count."""
        return request.app.state.runs.extend_hologram(run_id, payload.target_frames)

    @app.get("/runs/{run_id}", response_model=Job, response_model_exclude_none=True)
    def run_status(run_id: str, request: Request) -> dict:
        """Return the generation status and the available files on success."""
        return request.app.state.runs.status(run_id)

    @app.post("/runs/{run_id}/pause", response_model=Job, response_model_exclude_none=True)
    def pause_run(run_id: str, request: Request) -> dict:
        """Pause a queued run or request a pause at the worker's next checkpoint."""
        return request.app.state.runs.control(run_id, "pause")

    @app.post("/runs/{run_id}/resume", response_model=Job, response_model_exclude_none=True)
    def resume_run(run_id: str, request: Request) -> dict:
        """Continue generation with the original settings and run ID."""
        return request.app.state.runs.control(run_id, "resume")

    @app.post("/runs/{run_id}/cancel", response_model=Job, response_model_exclude_none=True)
    def cancel_run(run_id: str, request: Request) -> dict:
        """Stop a queued run or request cancellation of an active run."""
        return request.app.state.runs.control(run_id, "cancel")

    @app.post("/runs/{run_id}/check")
    def check_dataset(run_id: str, request: Request) -> dict:
        """Check a completed dataset and return its recoverability report."""
        return request.app.state.runs.check(run_id)

    @app.get("/runs/{run_id}/artifacts/{path:path}", response_class=FileResponse)
    def artifact(run_id: str, path: str, request: Request) -> FileResponse:
        """Download one of the files listed in the run's status."""
        file = request.app.state.runs.artifact(run_id, path)
        return FileResponse(file, filename=file.name)

    web = _web_directory()
    if (web / "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=web / "assets"), name="web-assets")
        app.mount("/gallery", StaticFiles(directory=web / "gallery"), name="web-gallery")

        @app.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(web / "index.html", headers={"Cache-Control": "no-cache"})

        @app.get("/fovea.svg", include_in_schema=False)
        def favicon() -> FileResponse:
            return FileResponse(web / "fovea.svg")
    else:
        @app.get("/", include_in_schema=False)
        def build_instructions() -> HTMLResponse:
            return HTMLResponse(
                "<title>Fovea Lab Synthetic Data</title><h1>Fovea Lab Synthetic Data</h1>"
                "<p>This installation is missing the web build. From a source checkout, run "
                "<code>pnpm --dir web install --frozen-lockfile</code> and <code>pnpm --dir web build</code>, "
                "then restart the API.</p><p><a href='/docs'>Open the HTTP API docs</a></p>",
                status_code=503,
            )

    return app


app = create_app()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
