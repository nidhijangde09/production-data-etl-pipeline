"""REST API extractor with pagination, exponential backoff retries, and error handling."""

import time
from typing import Any, Dict, List, Optional
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry
from etl.extractors.base import BaseExtractor, ExtractionResult
from etl.utils.logging import get_logger

logger = get_logger(__name__)


class RestApiExtractor(BaseExtractor):
    """Ingests data from RESTful APIs with pagination and resilient retry logic."""

    def __init__(
        self,
        base_url: str = "http://localhost:8000/api/v1",
        source_name: str = "REST_API_CRM",
        timeout: int = 10,
        max_retries: int = 3,
        backoff_factor: float = 0.5,
    ):
        super().__init__(source_name=source_name)
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = self._create_resilient_session(max_retries, backoff_factor)

    def _create_resilient_session(self, max_retries: int, backoff_factor: float) -> requests.Session:
        """Create a requests session configured with exponential backoff on transient errors."""
        session = requests.Session()
        retries = Retry(
            total=max_retries,
            backoff_factor=backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retries)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session

    def fetch_page(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Fetch a single JSON endpoint page with status validation."""
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        response = self.session.get(url, params=params, headers=headers, timeout=self.timeout)

        if response.status_code != 200:
            logger.error(
                f"REST API request failed with status {response.status_code}: {response.text}",
                extra={"stage": "extract", "source": self.source_name},
            )
            response.raise_for_status()

        try:
            return response.json()
        except ValueError as exc:
            raise ValueError(f"Invalid JSON response from {url}: {exc}") from exc

    def extract(
        self,
        endpoint: str = "sales",
        params: Optional[Dict[str, Any]] = None,
        paginate: bool = True,
        page_size: int = 50,
        max_pages: int = 100,
        watermark: Optional[str] = None,
        **kwargs: Any,
    ) -> ExtractionResult:
        """Extract data across paginated API responses and return consolidated DataFrame."""
        all_records: List[Dict[str, Any]] = []
        page = 1
        query_params = dict(params or {})
        query_params["page_size"] = page_size
        if watermark:
            query_params["updated_since"] = watermark

        while page <= max_pages:
            query_params["page"] = page
            try:
                data = self.fetch_page(endpoint=endpoint, params=query_params)
            except Exception as exc:
                logger.error(
                    f"API Extraction aborted on page {page}: {exc}",
                    extra={"stage": "extract", "source": self.source_name},
                )
                if not all_records:
                    raise
                break

            # Handle standard envelope formats: {"data": [...], "has_next": bool} or raw list [...]
            if isinstance(data, list):
                page_records = data
                has_next = len(data) == page_size
            elif isinstance(data, dict):
                page_records = data.get("data") or data.get("items") or data.get("results") or []
                has_next = data.get("has_next", False) or (len(page_records) == page_size)
            else:
                page_records = []
                has_next = False

            if not page_records:
                break

            all_records.extend(page_records)
            logger.debug(
                f"Extracted page {page} with {len(page_records)} records from API",
                extra={"stage": "extract", "source": self.source_name},
            )

            if not paginate or not has_next:
                break

            page += 1

        df = pd.DataFrame(all_records)
        if not df.empty:
            df.columns = [col.strip().lower().replace(" ", "_").replace("-", "_") for col in df.columns]

        logger.info(
            f"Completed REST API extraction: {len(df)} total records ingested across {page} pages",
            extra={"stage": "extract", "source": self.source_name, "records_processed": len(df)},
        )

        return ExtractionResult(
            source_system=self.source_name,
            dataframe=df,
            records_extracted=len(df),
            metadata={"endpoint": endpoint, "pages_fetched": page},
        )
