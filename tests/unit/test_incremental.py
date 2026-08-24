"""Unit tests for WatermarkManager and incremental tracking."""

from pathlib import Path
from etl.pipelines.watermark import WatermarkManager


class TestWatermarkManager:
    """Unit tests for watermark persistence and updates."""

    def test_watermark_persistence(self, tmp_path: Path):
        wm1 = WatermarkManager(storage_dir=tmp_path)
        assert wm1.get_watermark("SOURCE_A") is None

        wm1.update_watermark("SOURCE_A", "2026-01-15T12:00:00Z")
        assert wm1.get_watermark("SOURCE_A") == "2026-01-15T12:00:00Z"

        # Re-instantiate from same storage path to verify disk persistence
        wm2 = WatermarkManager(storage_dir=tmp_path)
        assert wm2.get_watermark("SOURCE_A") == "2026-01-15T12:00:00Z"

    def test_reset_watermark(self, tmp_path: Path):
        wm = WatermarkManager(storage_dir=tmp_path)
        wm.update_watermark("S1", "VAL1")
        wm.update_watermark("S2", "VAL2")

        wm.reset_watermark("S1")
        assert wm.get_watermark("S1") is None
        assert wm.get_watermark("S2") == "VAL2"

        wm.reset_watermark()
        assert len(wm.get_all_watermarks()) == 0
