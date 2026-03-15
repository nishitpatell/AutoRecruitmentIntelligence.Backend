from __future__ import annotations

import pandas as pd
from deltalake import DeltaTable

from app.core.config import Settings


class DeltaTableReader:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _candidate_paths(self, relative_path: str) -> list[str]:
        paths: list[str] = []

        if self._settings.bucket_name:
            paths.append(f"s3://{self._settings.bucket_name}/{relative_path}")

        paths.append(str(self._settings.local_lake_root / relative_path))
        return paths

    def read_table(self, relative_path: str) -> pd.DataFrame:
        for table_path in self._candidate_paths(relative_path):
            try:
                storage_options = (
                    self._settings.storage_options if table_path.startswith("s3://") else None
                )
                return DeltaTable(table_path, storage_options=storage_options).to_pandas()
            except Exception:
                continue

        return pd.DataFrame()
