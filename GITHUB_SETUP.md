# How to push the project to GitHub (2 minutes)

> 🌐 Русская версия: [GITHUB_SETUP.ru.md](GITHUB_SETUP.ru.md)

## 1. Create a repository
Open https://github.com/new
- Name: `black-hole-mvp` (or your own)
- **Private** — if you want the code visible only to you (recommended at the start).
- **Public** — if you are ready to open the code to everyone (the MIT license is already inside).
- Do NOT add a README/.gitignore from GitHub — they are already in the archive.

## 2. Unpack the archive and initialize git
```
tar -xzf black-hole-mvp-prototype.tar.gz
cd black-hole-mvp
git init -b main
git add .
git commit -m "Black Hole MVP: relay server + CLI client (BH v0.1)"
```

## 3. Link to GitHub and push
Replace YOUR_LOGIN and REPO_NAME:
```
git remote add origin https://github.com/YOUR_LOGIN/REPO_NAME.git
git push -u origin main
```
On the first push GitHub will ask you to sign in — via the browser or a Personal Access Token (Settings → Developer settings → Tokens).

## What is already prepared for the repository
- README.md — description and how to run
- .gitignore — excludes the database, __pycache__, .env
- LICENSE — MIT (replace the Copyright line with your own name if you like)
- Tests: `python tests/smoke_test.py`

## Checking secrets before publication
The code contains only dev default values (BH_SECRET, BH_PEPPER, disc_salt) — they are marked as "change me" and can be overridden via environment variables. There are no real secrets or personal data in the repository. If you later add SMS gateway keys, keep them only in .env (it is in .gitignore) and in server environment variables.
