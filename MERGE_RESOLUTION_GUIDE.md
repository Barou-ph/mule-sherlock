# Apply the integrated Mule Sherlock source to the in-progress Git merge

This ZIP intentionally contains source files and data, not the `.git` directory. Keep the original repository's `.git` folder so its merge can be completed after testing.

## 1. Back up and extract

1. Keep a backup of `D:\Downloads\mule-sherlock` before replacing files.
2. Extract this ZIP to a separate folder, for example `D:\Downloads\mule-sherlock-integrated`.
3. Do not copy `.env`, `.env.local`, `.git`, `third_party`, virtual environments or `node_modules` from one folder to another. Keep your existing backend `.env` and frontend `.env.local` locally.

## 2. Copy the integrated source into the original merge working tree

From PowerShell:

```powershell
$source = "D:\Downloads\mule-sherlock-integrated"
$target = "D:\Downloads\mule-sherlock"

robocopy $source $target /E /XD .git third_party venv .venv node_modules .next __pycache__ .pytest_cache /XF .env .env.local
```

`robocopy` may return exit code 1 or 3 when files were copied; those are normal. It must not copy `.git` or `third_party`.

Remove two obsolete paths that were replaced in this integration:

```powershell
Remove-Item "$target\docs\api-contract.md" -Force -ErrorAction SilentlyContinue
Remove-Item "$target\frontend\src\lib\api.ts" -Force -ErrorAction SilentlyContinue
```

## 3. Resolve and stage the merge (leave the submodule alone)

```powershell
cd D:\Downloads\mule-sherlock

git add .gitignore README.MD requirements.txt render.yaml scripts backend frontend docs data

git status
```

The Git conflict list should now be empty. If `third_party/AMLSim` is still shown as modified, leave it unstaged; it is a separate submodule working-tree change and is not part of this integration.

Do not use `git add .` because it could stage the unrelated submodule changes.

## 4. Verify the backend

```powershell
cd D:\Downloads\mule-sherlock\backend
.\.venv\Scripts\Activate.ps1
$env:MULE_DATA_DIR = "..\data"
pytest -q
```

Expected result for this source bundle: **110 passed**.

## 5. Install and verify the frontend

```powershell
cd D:\Downloads\mule-sherlock\frontend
npm ci
npm run lint
npm run typecheck
npm test
npm run build
```

Frontend checks still need to be run on the team's machine: npm registry access timed out in the review environment, so no frontend build pass is claimed here.

## 6. Run both applications

Backend terminal:

```powershell
cd D:\Downloads\mule-sherlock\backend
.\.venv\Scripts\Activate.ps1
$env:MULE_DATA_DIR = "..\data"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

Frontend terminal:

```powershell
cd D:\Downloads\mule-sherlock\frontend
npm run dev
```

Open `http://localhost:3000`; API docs are at `http://127.0.0.1:8001/docs`. The frontend's default API URL is port 8001. If Next.js chooses port 3001, the default backend CORS origins include it.

## 7. Complete the Git merge only after verification

```powershell
cd D:\Downloads\mule-sherlock
git status
git commit -m "Integrate frontend and complete investigation APIs"
git push origin backend-dev
```

Then create a pull request from `backend-dev` into `main`. Do not merge to `main` until the frontend checks and live product demo have passed.

## Verification limits

The backend test suite passed in the review environment. Live OpenAI inference still requires the team's own backend `OPENAI_API_KEY`; hosted deployment, persistent storage and browser E2E must be configured and verified by the team.
