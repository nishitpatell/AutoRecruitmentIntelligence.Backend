from __future__ import annotations

import importlib.util
from collections.abc import Callable

from app.core.config import Settings


class IngestScriptGateway:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._uploader = self._load_uploader()

    def _load_uploader(self) -> Callable[..., None]:
        ingest_path = self._settings.ingest_script_path
        if not ingest_path.exists():
            raise FileNotFoundError(f"ingest.py not found at: {ingest_path}")

        spec = importlib.util.spec_from_file_location("pipeline_ingest", ingest_path)
        if spec is None or spec.loader is None:
            raise ImportError("Unable to load ingestion module specification.")

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        uploader = getattr(module, "upload_raw_resume", None)
        if uploader is None:
            raise AttributeError("upload_raw_resume function was not found in ingest.py")

        return uploader

    def queue_resume(
        self,
        file_path: str,
        candidate_name: str,
        job_id: str,
        metadata: dict[str, str] | None = None,
    ) -> None:
        try:
            self._uploader(file_path, candidate_name, job_id, metadata=metadata)
        except TypeError:
            self._uploader(file_path, candidate_name, job_id)
