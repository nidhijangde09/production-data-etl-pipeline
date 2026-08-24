"""CSV file extractor supporting encoding fallback, schema normalization, and malformed row recovery."""

import glob
from pathlib import Path
from typing import Any, List, Optional
import pandas as pd
from etl.extractors.base import BaseExtractor, ExtractionResult
from etl.utils.logging import get_logger

logger = get_logger(__name__)


class CSVExtractor(BaseExtractor):
    """Ingests data from single or multiple CSV files."""

    ENCODINGS_TO_TRY = ["utf-8", "utf-8-sig", "latin-1", "cp1252"]

    def __init__(self, source_name: str = "CSV_SALES"):
        super().__init__(source_name=source_name)

    def extract_file(self, file_path: str | Path) -> pd.DataFrame:
        """Extract a single CSV file with robust encoding detection and empty file checking."""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"CSV source file not found: {path}")

        if path.stat().st_size == 0:
            logger.warning(f"CSV file is empty: {path}", extra={"stage": "extract", "source": self.source_name})
            return pd.DataFrame()

        df: Optional[pd.DataFrame] = None
        last_error: Optional[Exception] = None

        for encoding in self.ENCODINGS_TO_TRY:
            try:
                # Use on_bad_lines='warn' or default to capture recoverable lines
                df = pd.read_csv(
                    path,
                    encoding=encoding,
                    dtype=str,  # Read raw as strings to prevent premature conversion errors
                    keep_default_na=False,
                    on_bad_lines="skip",
                )
                logger.info(
                    f"Successfully read CSV '{path.name}' using encoding '{encoding}' ({len(df)} rows)",
                    extra={"stage": "extract", "source": self.source_name, "records_processed": len(df)},
                )
                break
            except (UnicodeDecodeError, pd.errors.ParserError) as exc:
                last_error = exc
                continue

        if df is None:
            raise ValueError(f"Failed to parse CSV '{path}' with supported encodings. Error: {last_error}")

        if df.empty:
            return df

        # Normalize column headers (lowercase, strip whitespace, replace special chars)
        df.columns = [col.strip().lower().replace(" ", "_").replace("-", "_") for col in df.columns]
        df["_source_file"] = path.name
        return df

    def extract(
        self,
        file_path: Optional[str | Path] = None,
        source_dir: Optional[str | Path] = None,
        pattern: str = "sales_*.csv",
        **kwargs: Any,
    ) -> ExtractionResult:
        """Extract data from a single CSV or all CSV matching a pattern in a directory."""
        files_to_read: List[Path] = []

        if file_path:
            p = Path(file_path)
            if p.exists():
                files_to_read.append(p)
            else:
                raise FileNotFoundError(f"Specified CSV path does not exist: {file_path}")
        elif source_dir:
            dir_path = Path(source_dir)
            if dir_path.exists():
                matched = glob.glob(str(dir_path / pattern))
                files_to_read.extend([Path(f) for f in sorted(matched)])
            else:
                logger.warning(f"Source directory does not exist: {source_dir}", extra={"stage": "extract"})

        if not files_to_read:
            logger.warning("No CSV files found for extraction.", extra={"stage": "extract", "source": self.source_name})
            return ExtractionResult(
                source_system=self.source_name,
                dataframe=pd.DataFrame(),
                records_extracted=0,
                metadata={"files_read": []},
            )

        dfs: List[pd.DataFrame] = []
        for file in files_to_read:
            file_df = self.extract_file(file)
            if not file_df.empty:
                dfs.append(file_df)

        combined_df = pd.concat(dfs, ignore_index=True) if dfs else pd.DataFrame()

        return ExtractionResult(
            source_system=self.source_name,
            dataframe=combined_df,
            records_extracted=len(combined_df),
            metadata={"files_read": [f.name for f in files_to_read]},
        )
