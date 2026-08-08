# Deploy guide

Two things to do: put the code on GitHub, then deploy it to Streamlit Cloud so
judges get a public link that always works (never a dead `10.x` network address).

## 1. Put the code on GitHub

```
cd regulatory-spine
git init
git add .
git commit -m "Regulatory Spine — SEBI TechSprint prototype"
git branch -M main
git remote add origin https://github.com/<your-username>/regulatory-spine.git
git push -u origin main
```

Your `.env` (the API key) is git-ignored and will NOT be uploaded. The
pre-extracted obligations in `data/prebuilt/` WILL be uploaded — that is what
lets judges run it with no key.

## 2. Deploy to Streamlit Cloud (the public link)

1. Go to https://share.streamlit.io and sign in with GitHub.
2. Click **New app**.
3. Choose your `regulatory-spine` repository, branch `main`.
4. Set **Main file path** to: `app/main.py`
5. Click **Deploy**.

In a couple of minutes you get a public URL like
`https://regulatory-spine.streamlit.app`. That is the link you put in the
"prototype/demo link" field of the submission. Anyone can open it, no install,
no key.

## 3. Local run (your backup during judging)

If the cloud link ever hiccups, run it locally and screen-share:

```
pip install -r requirements.txt
streamlit run app/main.py
```

Open the **Local URL** it prints (`http://localhost:8501`) — not the Network URL.

## 4. (Optional) Regenerate the extracted data with your key

The pre-extracted obligations already ship in the repo. To prove the AI does the
work — or to extend the corpus — run the real pipeline once:

```
cp config/.env.example .env      # then paste your OPENROUTER_API_KEY into .env
python -m spine.run_pipeline --corpus data/corpus
```

This regenerates `data/prebuilt/obligations.json` from the real PDFs using the
maker-checker pipeline. Commit the result and redeploy.
