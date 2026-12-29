"""The three CrewAI tools, bound to one repository."""
import json
from datetime import datetime, timezone

from crewai.tools import tool

import github_client as gh


def run_logged(name: str, func, owner: str, repo: str, log: list, caller: str):
    """Run a GitHub fetch and record what really happened."""
    entry = {"time": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"), "tool": name, "caller": caller}
    log.append(entry)
    try:
        result = func(owner, repo)
        entry["status"] = "success"
        return result
    except gh.GitHubError as error:
        entry["status"] = f"failed: {error}"
        raise


def build_tools(owner: str, repo: str, log: list) -> list:
    def call(name, func) -> str:
        try:
            return json.dumps(run_logged(name, func, owner, repo, log, "agent"))
        except gh.GitHubError as error:
            return f"Tool error: {error}"

    @tool("repository_info")
    def repository_info() -> str:
        """Get the repository's name, description, stars, forks, open issues and owner."""
        return call("Repository Info", gh.get_repo_info)

    @tool("language_analyzer")
    def language_analyzer() -> str:
        """Get the programming languages used, in bytes and percent."""
        return call("Language Analyzer", gh.get_languages)

    @tool("readme_reader")
    def readme_reader() -> str:
        """Fetch and decode the README so it can be summarized and explained."""
        return call("README Reader", gh.get_readme)

    return [repository_info, language_analyzer, readme_reader]
