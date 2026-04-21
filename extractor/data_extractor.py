"""
Data Extractor — Extracts structured data from web pages and saves to file.

Supports JSON, CSV, and HTML output formats with automatic format detection
and proper error handling.
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup

from config import settings

logger = logging.getLogger(__name__)


class DataExtractor:
    """
    Extracts structured data from web pages and saves in multiple formats.

    PATTERN: Single Responsibility
    WHY: This class does ONE thing: extract and format data. It doesn't
         know about the AI agent, doesn't control the browser lifecycle,
         and doesn't handle HTTP requests. It receives a browser reference
         only to read page content.
    """

    def __init__(self, output_dir: Optional[str] = None) -> None:
        """
        Initialize the extractor.

        Args:
            output_dir: Directory for output files (defaults to settings)
        """
        self._output_dir = Path(output_dir or settings.data_output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)

    async def extract_fields(
        self,
        browser: Any,
        fields: Dict[str, str],
    ) -> Dict[str, Any]:
        """
        Extract multiple named fields from the current page.

        Args:
            browser: BrowserController instance with an active page
            fields: Map of field_name → CSS selector or instruction

        Returns:
            Dict of field_name → extracted value (None if extraction failed)
        """
        if not fields or not isinstance(fields, dict):
            logger.warning("extract_fields called with empty/invalid fields")
            return {}

        results: Dict[str, Any] = {}

        for field_name, selector in fields.items():
            try:
                value = await self._extract_single(browser, selector)
                results[field_name] = value
                logger.info(
                    "Extracted '%s': %s",
                    field_name,
                    str(value)[:100] if value else "None",
                )
            except Exception as exc:
                logger.warning(
                    "Failed to extract '%s' with '%s': %s",
                    field_name,
                    selector,
                    exc,
                )
                results[field_name] = None

        return results

    async def _extract_single(self, browser: Any, selector: str) -> Any:
        """
        Extract value for a single CSS selector.

        Automatically handles single values and lists.

        Args:
            browser: BrowserController instance
            selector: CSS selector or description

        Returns:
            Single string, list of strings, parsed table data, or None
        """
        try:
            # Get all matching elements
            items = await browser.get_all_matching(selector)

            if not items:
                # Try getting innerHTML for complex structures (tables)
                html = await browser.execute_javascript(
                    f"""(() => {{
                        const el = document.querySelector('{selector}');
                        return el ? el.innerHTML : null;
                    }})()"""
                )
                if html:
                    parsed = self._parse_table_html(html)
                    return parsed if parsed else html
                return None

            if len(items) == 1:
                return items[0]

            return items

        except Exception as exc:
            logger.error("Extraction error for '%s': %s", selector, exc)
            return None

    def _parse_table_html(self, html: str) -> Optional[List[Dict[str, str]]]:
        """
        Parse an HTML table into a list of row dictionaries.

        Args:
            html: HTML content (may or may not contain a table)

        Returns:
            List of {header: value} dicts, or None if no valid table found
        """
        if not html or not isinstance(html, str):
            return None

        try:
            soup = BeautifulSoup(html, "html.parser")
            table = soup.find("table")
            if not table:
                return None

            headers = [th.get_text(strip=True) for th in table.find_all("th")]
            rows: List[Any] = []

            for tr in table.find_all("tr"):
                cells = [td.get_text(strip=True) for td in tr.find_all("td")]
                if cells and headers and len(cells) == len(headers):
                    rows.append(dict(zip(headers, cells)))
                elif cells:
                    rows.append(cells)

            return rows if rows else None

        except Exception as exc:
            logger.debug("Could not parse table HTML: %s", exc)
            return None

    # ─── File Output Methods ─────────────────────────────────────────

    def save_as_json(self, data: Any, filepath: str) -> bool:
        """
        Save data to a JSON file.

        Args:
            data: Any JSON-serializable data
            filepath: Output file path

        Returns:
            True if saved successfully, False otherwise
        """
        try:
            path = Path(filepath)
            path.parent.mkdir(parents=True, exist_ok=True)

            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False, default=str)

            logger.info("Data saved to JSON: %s", path)
            return True
        except Exception as exc:
            logger.error("Failed to save JSON to %s: %s", filepath, exc)
            return False

    def save_as_csv(self, data: List[Dict[str, Any]], filepath: str) -> bool:
        """
        Save a list of dictionaries to a CSV file.

        Args:
            data: List of row dictionaries
            filepath: Output file path

        Returns:
            True if saved successfully, False otherwise
        """
        if not data or not isinstance(data, list):
            logger.error("CSV data must be a non-empty list of dictionaries")
            return False

        try:
            path = Path(filepath)
            path.parent.mkdir(parents=True, exist_ok=True)

            # Collect all unique keys from all rows
            fieldnames: List[str] = []
            seen_keys: set = set()
            for row in data:
                if isinstance(row, dict):
                    for key in row.keys():
                        if key not in seen_keys:
                            fieldnames.append(key)
                            seen_keys.add(key)

            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                for row in data:
                    if isinstance(row, dict):
                        writer.writerow(row)
                    else:
                        logger.warning("Skipped non-dict row in CSV data: %s", type(row))

            logger.info("Data saved to CSV: %s", path)
            return True
        except Exception as exc:
            logger.error("Failed to save CSV to %s: %s", filepath, exc)
            return False

    def save_as_html(
        self,
        data: Any,
        filepath: str,
        title: str = "Extracted Data",
    ) -> bool:
        """
        Save data as a styled HTML report.

        Args:
            data: Data to render (list of dicts → table, else JSON)
            filepath: Output file path
            title: HTML page title

        Returns:
            True if saved successfully, False otherwise
        """
        try:
            path = Path(filepath)
            path.parent.mkdir(parents=True, exist_ok=True)

            if isinstance(data, list) and data and isinstance(data[0], dict):
                content_html = self._create_table_html(data)
            else:
                escaped = json.dumps(data, indent=2, ensure_ascii=False, default=str)
                content_html = f"<pre>{escaped}</pre>"

            html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{title}</title>
    <style>
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0; padding: 20px;
            background: #1a1a2e; color: #eee;
        }}
        h1 {{
            color: #e94560; margin-bottom: 20px;
            border-bottom: 2px solid #e94560; padding-bottom: 10px;
        }}
        table {{
            border-collapse: collapse; width: 100%;
            background: #16213e; border-radius: 8px; overflow: hidden;
        }}
        th {{ background: #0f3460; color: #e94560; padding: 14px; text-align: left; }}
        td {{ padding: 12px 14px; border-bottom: 1px solid #1a1a2e; }}
        tr:hover {{ background: #1a1a3e; }}
        pre {{
            background: #16213e; padding: 20px;
            border-radius: 8px; overflow-x: auto;
            color: #a8dadc; font-size: 14px;
        }}
    </style>
</head>
<body>
    <h1>{title}</h1>
    {content_html}
</body>
</html>"""

            with open(path, "w", encoding="utf-8") as f:
                f.write(html)

            logger.info("Data saved to HTML: %s", path)
            return True
        except Exception as exc:
            logger.error("Failed to save HTML to %s: %s", filepath, exc)
            return False

    def _create_table_html(self, data: List[Dict[str, Any]]) -> str:
        """
        Create an HTML table from a list of dictionaries.

        Args:
            data: List of row dictionaries

        Returns:
            HTML table string
        """
        if not data:
            return "<p>No data to display</p>"

        # Preserve key order from first row, then add any extras
        keys: List[str] = []
        seen: set = set()
        for row in data:
            for key in row.keys():
                if key not in seen:
                    keys.append(key)
                    seen.add(key)

        rows_html = []
        for row in data:
            cells = "".join(f"<td>{row.get(key, '')}</td>" for key in keys)
            rows_html.append(f"<tr>{cells}</tr>")

        headers = "".join(f"<th>{key}</th>" for key in keys)

        return f"""<table>
<tr>{headers}</tr>
{''.join(rows_html)}
</table>"""

    def get_output_path(self, task_id: str, fmt: str = "json") -> str:
        """
        Get the output file path for a task result.

        Args:
            task_id: Unique task identifier
            fmt: Output format extension (json, csv, html)

        Returns:
            Full file path as string
        """
        # Sanitize task_id to prevent path traversal
        safe_id = "".join(c for c in task_id if c.isalnum() or c in "_-")
        if not safe_id:
            safe_id = "output"

        safe_fmt = fmt if fmt in ("json", "csv", "html") else "json"
        return str(self._output_dir / f"{safe_id}.{safe_fmt}")
