# My Drive AI Assistant

Ask questions about all the PDFs and Excel files in a Google Drive folder,
from your phone, for free.

## How it works
1. You paste a Drive folder link into the app.
2. It reads every PDF/Excel file in that folder (and subfolders).
3. It chunks the text and embeds it locally (free, no API cost).
4. When you ask a question, it finds the most relevant chunks and asks
   Gemini to answer using only that context.

---

## Step 1 — One-time login (on your computer, not your phone)

You need this to happen once so the hosted app can access your Drive
without you logging in every time.

```bash
cd drive-ai-assistant
pip install google-auth-oauthlib google-api-python-client
```

Put your `credentials.json` (the OAuth client file you downloaded from
Google Cloud Console) in this folder, then run:

```bash
python local_login.py
```

A browser window opens. Log into the Google account that owns your Drive
files, click Allow. A `token.json` file will appear in this folder.

**Open `token.json` and copy its entire contents** — you'll need it in Step 3.

---

## Step 2 — Push this folder to GitHub

Streamlit Cloud deploys from a GitHub repo.

```bash
git init
git add app.py drive_utils.py process_utils.py requirements.txt README.md
git commit -m "Drive AI assistant"
```

**Important:** do NOT commit `credentials.json` or `token.json` — those are
secrets, not code. Add a `.gitignore`:

```
credentials.json
token.json
```

Create a new repo on github.com, then:

```bash
git remote add origin https://github.com/YOUR_USERNAME/drive-ai-assistant.git
git branch -M main
git push -u origin main
```

---

## Step 3 — Deploy on Streamlit Community Cloud (free)

1. Go to share.streamlit.io and sign in with GitHub.
2. Click **New app**, pick your `drive-ai-assistant` repo, main branch,
   and `app.py` as the entry point.
3. Before/after deploying, open **Settings → Secrets** and paste:

```toml
GEMINI_API_KEY = "your-gemini-api-key-here"
GOOGLE_TOKEN_JSON = '''PASTE THE FULL CONTENTS OF token.json HERE'''
```

4. Deploy. You'll get a public URL like
   `https://your-app-name.streamlit.app` — open that on your phone,
   bookmark it, and you're done.

---

## Step 4 — Use it

1. Open the app URL on your phone.
2. In the sidebar, paste your Google Drive **folder** link
   (right-click the folder in Drive → "Get link").
3. Tap **Load / Refresh files** — first run takes a few minutes for 100+ files.
4. Ask questions in the chat box.

Re-run "Load / Refresh files" any time you add new files to the folder —
free hosting doesn't persist the index between app restarts, so re-indexing
after the app has been idle a while is expected.

---

## Notes & limits
- Free Gemini API tier has a request-per-minute limit — fine for personal
  use, but don't fire off dozens of questions per second.
- Streamlit Cloud free apps "sleep" after inactivity; the first load after
  a while takes ~20–30 seconds to wake up.
- Your `token.json` refresh token can expire if unused for 6 months, or if
  you change your Google account password — just re-run `local_login.py`
  and update the Streamlit secret if that happens.
