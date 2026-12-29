"""RepoPilot AI: Streamlit dashboard."""
import html
import re

import pandas as pd
import streamlit as st

import github_client as gh
from agent import AgentError, ask_agent, validate_key
from memory_store import MemoryStore
from tools import run_logged

st.set_page_config(page_title="RepoPilot AI", page_icon="🧭", layout="wide")
st.markdown("""<style>
.hero{background:#0d1117;color:#f0f6fc;padding:1.2rem 1.5rem;border-radius:8px;border:1px solid #30363d}
.hero h1{color:#f0f6fc;font-size:1.7rem;margin:0;padding:0}.hero p{margin:.3rem 0 0;color:#9da7b3}
[data-testid="stMetric"]{border:1px solid rgba(128,128,128,.35);border-radius:6px;padding:.8rem}
.bar{display:flex;height:12px;border-radius:6px;overflow:hidden;gap:2px;margin:.5rem 0}
.stButton button[kind="primary"]{background:#238636;border-color:#238636}
</style><div class="hero"><h1>RepoPilot AI</h1><p>Ask questions about any public GitHub repository.</p></div>""",
            unsafe_allow_html=True)

COLORS = ["#3572A5", "#f1e05a", "#e34c26", "#2b7489", "#89e051", "#b07219", "#701516", "#00ADD8"]
STYLES = ["Concise", "Detailed", "Beginner friendly"]
state = st.session_state
for key, value in {"analysis": None, "messages": [], "log": [], "models": [], "store": None, "past": []}.items():
    state.setdefault(key, value)


def secret(name: str) -> str:
    try:
        return st.secrets.get(name, "")
    except FileNotFoundError:
        return ""


def clean(text: str) -> str:
    """Drop remote images so untrusted text cannot trigger outside requests."""
    return re.sub(r"!\[[^\]]*\](\([^)]*\)|\[[^\]]*\])?|<img[^>]*>", "", text)


with st.sidebar:
    st.header("Gemini")
    api_key = st.text_input("API key", type="password", help="Kept only for this session.")
    if state.get("checked_key") != api_key:
        state.models = []
    if st.button("Validate key", disabled=not api_key):
        try:
            state.models, state.checked_key = validate_key(api_key.strip()), api_key
        except AgentError as error:
            st.error(str(error))
    if state.models:
        st.success(f"Key accepted. Using {state.models[0]}")

    st.header("Long-term memory (optional)")
    uri = st.text_input("MongoDB Atlas URI", type="password") or secret("MONGODB_URI")
    profile = st.text_input("Private memory ID", type="password",
                            help="Anyone who knows this ID on this database can see its history.")
    if st.button("Connect memory", disabled=not (uri and profile)):
        try:
            state.store = MemoryStore(uri, profile)
            saved = state.store.load()
            state.style = saved.get("style", STYLES[0])
            state.past = [r.replace("%2E", ".") for r in saved.get("repos", {})]
        except ValueError as error:
            state.store = None
            st.error(str(error))
    style = st.selectbox("Answer style", STYLES, key="style")
    if state.store:
        st.caption("Memory connected.")
        state.store.save_style(style)
        if state.past:
            st.write("Previously analyzed")
            st.code("\n".join(state.past[-10:]), language=None)
        if st.button("Forget my saved data"):
            state.store.forget()
            state.store, state.past = None, []
            st.rerun()

    st.divider()
    if st.button("New Chat", width="stretch"):
        state.messages = []
    if st.button("Clear Analysis", width="stretch"):
        state.analysis, state.messages, state.log = None, [], []


def run_agent(question: str, history: list) -> str | None:
    a = state.analysis
    try:
        with st.status("RepositoryAnalystAgent is working") as status:
            text, model = ask_agent(api_key.strip(), state.models, a["owner"], a["repo"], question,
                                    history, style, state.log, status.write)
            status.update(label=f"Answered with {model}", state="complete")
        return clean(text)
    except AgentError as error:
        st.error(str(error))
        return None


url = st.text_input("GitHub repository URL", placeholder="https://github.com/streamlit/streamlit")
if st.button("Analyze Repository", type="primary"):
    try:
        owner, repo = gh.parse_repo_url(url)
        state.analysis, state.messages, state.log = None, [], []
        with st.spinner("Reading the repository"):
            state.analysis = {
                "owner": owner, "repo": repo, "summary": None,
                "info": run_logged("Repository Info", gh.get_repo_info, owner, repo, state.log, "analyze button"),
                "languages": run_logged("Language Analyzer", gh.get_languages, owner, repo, state.log, "analyze button"),
                "readme": run_logged("README Reader", gh.get_readme, owner, repo, state.log, "analyze button"),
            }
        if state.store:
            state.store.save_repo(state.analysis["info"]["name"])
            state.past.append(state.analysis["info"]["name"])
        if state.models:
            state.analysis["summary"] = run_agent(
                "Use all three tools. Summarize the README, then explain the technology and architecture "
                "it describes, separating documented facts from inference.", [])
    except gh.GitHubError as error:
        st.error(str(error))

main, side = st.columns([3, 1])
with main:
    a = state.analysis
    if not a:
        st.info("Paste a repository URL and select Analyze Repository. Add a Gemini key for AI answers.")
    else:
        info = a["info"]
        st.subheader(info["name"])
        st.text(info["description"])
        for column, (label, value) in zip(st.columns(4), [
            ("Stars", f"{info['stars']:,}"), ("Forks", f"{info['forks']:,}"),
            ("Open issues and PRs", f"{info['open_issues']:,}"), ("Owner", info["owner"])]):
            column.metric(label, value)

        overview, docs, chat = st.tabs(["Languages", "README", "Chat"])
        with overview:
            if a["languages"]:
                segments = "".join(
                    f'<span title="{html.escape(n)}" style="width:{v["percent"]}%;background:{COLORS[i % 8]}"></span>'
                    for i, (n, v) in enumerate(a["languages"].items()))
                st.markdown(f'<div class="bar">{segments}</div>', unsafe_allow_html=True)
                frame = pd.DataFrame([{"Language": n, "Percent": v["percent"]} for n, v in a["languages"].items()])
                st.bar_chart(frame, x="Language", y="Percent", color="#3572A5")
                st.dataframe(frame, hide_index=True)
            else:
                st.write("GitHub reports no programming languages.")
        with docs:
            if a["summary"]:
                st.markdown(a["summary"])
            elif state.models:
                if st.button("Generate AI summary"):
                    a["summary"] = run_agent("Summarize the README and give a technical explanation.", [])
                    if a["summary"]:
                        st.rerun()
            else:
                st.caption("Validate a Gemini key to get an AI summary and explanation.")
            readme = a["readme"]
            if readme["outline"]:
                st.write("README sections")
                st.text("\n".join(readme["outline"]))
            with st.expander("README source" + (" (truncated)" if readme["truncated"] else "")):
                st.code(readme["text"] or "No README found.", language="markdown")
        with chat:
            for message in state.messages:
                st.chat_message(message["role"]).markdown(message["content"])
            question = st.chat_input("Ask about this repository", disabled=not state.models)
            if question:
                st.chat_message("user").markdown(question)
                answer = run_agent(question, state.messages)
                if answer:
                    state.messages += [{"role": "user", "content": question},
                                       {"role": "assistant", "content": answer}]
                    st.rerun()
with side:
    st.subheader("Agent Activity")
    if not state.log:
        st.caption("No tool runs yet.")
    for entry in reversed(state.log[-15:]):
        icon = "✅" if entry.get("status") == "success" else "⚠️"
        st.write(f"{icon} {entry['tool']}")
        st.caption(f"{entry['time']}, by {entry['caller']}")
