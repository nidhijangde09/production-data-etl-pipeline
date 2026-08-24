"""Watermark state manager enabling deterministic incremental ingestion."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional
from etl.utils.logging import get_logger

logger = get_logger(__name__)


class WatermarkManager:
    """Manages persistent watermarks (timestamps / high-water marks) across pipeline runs."""

    def __init__(self, storage_dir: str | Path = "./data/metadata"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.storage_dir / "watermarks.json"
        self._state: Dict[str, str] = self._load_state()

    def _load_state(self) -> Dict[str, str]:
        """Load persistent watermark state dictionary."""
        if not self.state_file.exists():
            return {}
        try:
            with open(self.state_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as exc:
            logger.warning(f"Could not read watermark state file, initializing fresh: {exc}")
            return {}

    def _save_state(self) -> None:
        """Persist state dictionary to disk atomically."""
        try:
            temp_file = self.state_file.with_suffix(".tmp")
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump(self._state, f, indent=2)
            temp_file.replace(self.state_file)
        except Exception as exc:
            logger.error(f"Failed to save watermark state: {exc}")

    def get_watermark(self, source_name: str) -> Optional[str]:
        """Retrieve last recorded watermark for a source."""
        return self._state.get(source_name)

    def update_watermark(self, source_name: str, watermark_value: str) -> None:
        """Update and persist new high-water mark for a source."""
        if not watermark_value:
            return
        self._state[source_name] = str(watermark_value)
        self._save_state()
        logger.info(
            f"Updated watermark for source '{source_name}' -> {watermark_value}",
            extra={"stage": "watermark", "source": source_name},
        )

    def reset_watermark(self, source_name: Optional[str] = None) -> None:
        """Reset watermark for a specific source or all sources."""
        if source_name:
            self._state.pop(source_name, None)
            logger.info(f"Reset watermark for source '{source_name}'", extra={"stage": "watermark"})
        else:
            self._state.clear()
            logger.info("Reset watermarks for ALL sources.", extra={"stage": "watermark"})
        self._save_state()

    def get_all_watermarks(self) -> Dict[str, str]:
        """Return a copy of all current watermarks."""
        return dict(self._state)
