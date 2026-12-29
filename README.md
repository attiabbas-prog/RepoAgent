# RepoPilot AI

A CrewAI agent (`RepositoryAnalystAgent`, Gemini) that analyzes public GitHub repositories.
Python 3.12. No GitHub token needed.

## Deploy using only your browser
1. Unzip `RepoPilot_AI.zip` on your computer.
2. On github.com, select **+ > New repository**, name it `repopilot-ai` and create it.
3. Select **uploading an existing file**, drag in all seven files, then **Commit changes**.
4. Sign in at share.streamlit.io with GitHub and select **Create app** (deploy from GitHub).
5. Choose the repository, branch `main`, main file `app.py`.
6. Open **Advanced settings**, choose **Python 3.12**, then **Deploy**.
7. In the running app, paste a Gemini key from aistudio.google.com/apikey and select **Validate key**.

## Optional MongoDB Atlas memory
1. At mongodb.com/atlas, create a free cluster and a database user.
2. Under **Network Access**, allow your app to connect. Community Cloud has no fixed IP, so this
   usually means `0.0.0.0/0`; use a strong password and a user limited to the `repopilot` database.
3. Copy the connection string into the sidebar, or add it in the app's **Secrets**:
   `MONGODB_URI = "your-connection-string"`
4. Choose a long, hard-to-guess memory ID and select **Connect memory**.

## Good to know
- GitHub allows 60 unauthenticated requests per hour per IP. Shared cloud IPs can hit this sooner.
- The agent reads metadata, languages and the README (first 12,000 characters), not source code.
- The memory ID is not a login. Do not share a database secret on a public app you don't trust.
- Never commit API keys or connection strings.
- Model names change. Edit `MODELS` in `agent.py` when Google retires one.
