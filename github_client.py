"""Small client for the public GitHub REST API (no token needed)."""
import base64
import re
import time

import requests

API = "https://api.github.com/repos"
_cache: dict[str, tuple[float, dict]] = {}


class GitHubError(Exception):
    """A readable GitHub failure."""


def parse_repo_url(url: str) -> tuple[str, str]:
    match = re.fullmatch(
        r"(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9._-]+?)(?:\.git)?/?",
        url.strip(),
    )
    if not match or match[2] in {".", ".."}:
        raise GitHubError("Enter a URL like https://github.com/owner/repository")
    return match[1], match[2]


def _get(path: str) -> dict:
    hit = _cache.get(path)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    try:
        response = requests.get(
            f"{API}/{path}",
            headers={"Accept": "application/vnd.github+json", "User-Agent": "RepoPilot-AI"},
            timeout=15,
        )
        if response.status_code == 404:
            raise GitHubError("Not found. The repository must exist and be public.")
        if response.status_code in (403, 429) and response.headers.get("X-RateLimit-Remaining") == "0":
            reset = int(response.headers.get("X-RateLimit-Reset", 0))
            minutes = max(1, int((reset - time.time()) / 60) + 1)
            raise GitHubError(f"GitHub's hourly limit is used up. Try again in about {minutes} minutes.")
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError) as error:
        raise GitHubError(f"GitHub request failed ({type(error).__name__}). Please retry.") from error
    _cache[path] = (time.time(), data)
    return data


def get_repo_info(owner: str, repo: str) -> dict:
    d = _get(f"{owner}/{repo}")
    return {
        "name": d["full_name"],
        "description": d.get("description") or "No description",
        "stars": d["stargazers_count"],
        "forks": d["forks_count"],
        # GitHub counts open pull requests as issues in this field.
        "open_issues": d["open_issues_count"],
        "owner": d["owner"]["login"],
    }


def get_languages(owner: str, repo: str) -> dict:
    data = _get(f"{owner}/{repo}/languages")
    total = sum(data.values()) or 1
    return {name: {"bytes": size, "percent": round(size * 100 / total, 1)} for name, size in data.items()}


def get_readme(owner: str, repo: str, limit: int = 12000) -> dict:
    try:
        data = _get(f"{owner}/{repo}/readme")
    except GitHubError as error:
        if str(error).startswith("Not found"):
            return {"text": "", "outline": [], "truncated": False}
        raise
    text = base64.b64decode(data.get("content", "")).decode("utf-8", errors="replace")
    outline = re.findall(r"^#{1,3}\s+(.+)$", text, flags=re.M)[:12]
    return {"text": text[:limit], "outline": outline, "truncated": len(text) > limit}
