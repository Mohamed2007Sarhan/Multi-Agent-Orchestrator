"""
Discovery Layer: when AI encounters unknown requirements, search online or locally
and integrate the information safely into context for the next AI call.
"""

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from config.settings import PROJECT_ROOT
from core.logging_config import get_logger

logger = get_logger("discovery")

# Optional: set DISCOVERY_SEARCH_API_KEY for a search API (e.g. SerpAPI, Bing)
DISCOVERY_SEARCH_API = os.getenv("DISCOVERY_SEARCH_API", "").strip()  # e.g. "serpapi", "duckduckgo"
DISCOVERY_SEARCH_API_KEY = os.getenv("DISCOVERY_SEARCH_API_KEY", "").strip()
DISCOVERY_MAX_RESULTS = int(os.getenv("DISCOVERY_MAX_RESULTS", "5"))
DISCOVERY_LOCAL_SEARCH = os.getenv("DISCOVERY_LOCAL_SEARCH", "true").lower() == "true"


def search_local(query: str, base_path: Optional[Path] = None, max_results: int = 10) -> List[Dict[str, Any]]:
    """
    Search local files by name and content (simple text match).
    Returns list of {path, snippet} for safe inclusion in context.
    """
    base = base_path or PROJECT_ROOT
    if not base.exists():
        return []
    results = []
    query_lower = query.lower()
    try:
        for root, dirs, files in os.walk(base):
            # Skip hidden and common non-source dirs
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "__pycache__", ".venv", "venv")]
            for f in files:
                if len(results) >= max_results:
                    return results
                path = Path(root) / f
                try:
                    if query_lower in f.lower():
                        results.append({"path": str(path), "snippet": f"Filename matches: {f}"})
                        continue
                    if path.suffix in (".py", ".txt", ".md", ".json", ".yaml", ".yml"):
                        text = path.read_text(encoding="utf-8", errors="ignore")[:2000]
                        if query_lower in text.lower():
                            results.append({"path": str(path), "snippet": text[:200] + "..."})
                except Exception:
                    continue
    except Exception as e:
        logger.warning("discovery_local_error", error=str(e))
    return results


async def search_web_simple(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """
    Simple web discovery via DuckDuckGo HTML (no API key).
    Returns list of {title, link, snippet} for context.
    """
    results = []
    try:
        url = "https://html.duckduckgo.com/html/"
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            resp = await client.post(url, data={"q": query}, headers={"User-Agent": "MultiAgentOrchestrator/1.0"})
            if resp.status_code != 200:
                return results
            html = resp.text
        # Minimal parsing: find result blocks (no beautifulsoup required)
        for block in re.findall(r'<a[^>]+class="result__a"[^>]*>([^<]+)</a>', html)[:max_results]:
            title = re.sub(r"<[^>]+>", "", block).strip()
            if title:
                results.append({"title": title[:200], "snippet": title})
        for link in re.findall(r'<a[^>]+class="result__url"[^>]+href="([^"]+)"', html)[:max_results]:
            if link and link.startswith("http"):
                if len(results) < max_results:
                    results.append({"link": link[:300], "snippet": link})
    except Exception as e:
        logger.warning("discovery_web_error", error=str(e))
    return results[:max_results]


def format_discovery_context(local: List[Dict], web: List[Dict]) -> str:
    """Format discovery results as a safe string for AI context."""
    parts = []
    if local:
        parts.append("Local search results:")
        for r in local[:DISCOVERY_MAX_RESULTS]:
            parts.append(f"  - {r.get('path', '')}: {r.get('snippet', '')[:150]}")
    if web:
        parts.append("Web search results:")
        for r in web[:DISCOVERY_MAX_RESULTS]:
            parts.append(f"  - {r.get('title', r.get('link', ''))}: {r.get('snippet', '')[:150]}")
    return "\n".join(parts) if parts else ""


async def discover(query: str, use_web: bool = True, use_local: bool = True) -> Dict[str, Any]:
    """
    Run discovery for an unknown requirement. Returns context dict with
    local_results, web_results, and formatted_context for injection into AI prompt.
    """
    local: List[Dict[str, Any]] = []
    web: List[Dict[str, Any]] = []
    if use_local and DISCOVERY_LOCAL_SEARCH:
        local = search_local(query, max_results=DISCOVERY_MAX_RESULTS)
    if use_web and query.strip():
        web = await search_web_simple(query, max_results=DISCOVERY_MAX_RESULTS)
    formatted = format_discovery_context(local, web)
    logger.info("discovery_completed", query=query[:100], local_count=len(local), web_count=len(web))
    return {
        "local_results": local,
        "web_results": web,
        "formatted_context": formatted,
        "query": query,
    }
