# Log - Vinoria SAWADOGO (Team B, model platform and application)

## Role and scope

- Module I own, for the whole project: module 4, student interface and continuous delivery (`app/`, `deploy/`, `docker-compose.yml`, `.github/workflows/publish.yml`). Second reviewer: Larissa.
- Tasks I implement for the merged v0.1 + v0.2 milestones (deadline 12/12, 8 points): T8 Dockerfile, compose and GHCR publish workflow (3), T9 interface skeleton (2), T10 interface connected to `/chat` with the dialogue thread (3).
- Tasks for the next milestones (v0.3, v1.0) will be added here with their date once they are assigned.

## 03/12/2026

- Installed Docker Desktop with WSL 2. The first install failed because the Windows feature Virtual Machine Platform was not enabled, and enabling it needs administrator rights. Enabled it with administrator rights and ran the installer again. Checked the install with `docker run hello-world`.
- Cloned the repository and read its content: `deploy/` and `docker-compose.yml` empty, no `requirements.txt`, no `gateway/main.py` yet.
- Decision: a temporary placeholder app (`deploy/placeholder.py`) and an `APP_MODULE` variable in the Dockerfile, so the image can start before Solange's service exists. Once her service is merged, one line changes to `gateway.main:app`.
- Decision: the Ollama service sits in a compose profile (`slm`), so a plain `docker compose up` needs no GPU and no API key.
- Built and ran the image locally and checked the `/docs` page on `localhost:8000`.
- Opened PR #7 (`ci/docker-publish`): Dockerfile, `docker-compose.yml`, `.dockerignore`, `requirements.txt`, `publish.yml`.
- AI use 1: asked AI to draft the Dockerfile, the compose file and the workflow. I adapted the paths to our repository, built and ran everything, and kept only what I could test.

## 05/12/2026

- Solange reviewed PR #7 against her `/chat` service (PR #11) and asked for changes: merge conflict on `requirements.txt`, add `httpx`, add `DB_PATH` in the Dockerfile, pin `opentelemetry-api`, check that the image name is lowercase.
- Merged `origin/main` into my branch, solved the add/add conflict on `requirements.txt` by keeping both lists, added `httpx>=0.27` and `opentelemetry-api<1.46`, added `ENV DB_PATH=/data/socrate.db`, wrote the lowercase image name in `publish.yml`. Retested `/health` in the image. Commit `b31529f`, then answered Solange on the PR.
- Dead end: I created `requirements.txt` on my branch while the contracts PR had added its own on `main`, which caused the conflict. Lesson: run `git fetch` and merge `main` before asking for a review, and ask the owner of the service which packages the image needs.
- Lesson: the CI startup test uses `docker run`, not compose, so every setting the service needs must also exist as an `ENV` in the Dockerfile.
- AI use 2: used AI to understand each review point and the merge conflict steps. I did the merge, the edits and the tests myself.

## 07/12/2026

- Reviewed PR #16 (Solange's log): approved.
- Reviewed PR #15 (Team B responsibilities and task assignment): checked the 12 tasks against our task table, the point totals (8, 6, 5, 8), the module owners and the review ring. Approved. Reviews done so far: 2 of the 6 required.
- Next:log-additions.md

## 09/12/2026

- Solange approved PR #7. On PR #29 she asked me to merge #7 first and rebase my log branch so that it holds only my log file. Done.

## 10/12/2026

- PR #7 and PR #29 merged. The "Publish image" runs on `main` are green and the package `socrate-g2` appears under Packages. `/health` answers on the image.
- Lesson: `docker compose up --build` gives my local build the same name as the published image, so `docker run` can use the local copy even when `docker pull` is denied. Remove the local image with `docker rmi` before testing the published one.

## 12/12/2026

- Solange sent the `/chat` contract: `POST /chat`, start a session with `message`, `code` and `tests`, continue with `session_id` and `message`, answer with `session_id` and `turn.reply`, `turn.hint_level`. Her PR #11 is merged, so the gateway can replace my placeholder.
- T9: built the interface skeleton in `app/` (`index.html`, `styles.css`, `script.js`) from the Socra template and style guide: navigation bar, hero, input card with tabs, dialogue view. Decision: plain HTML, CSS and JavaScript with no build tools.
- T10: connected the interface to `/chat`. Decisions: relative URL `/chat` so the gateway serves page and API on one address (no CORS), keep the `session_id` and send it back on every message, show `turn.reply` and the hint level, show a clear message for the errors 404, 422, 429, 502 and 504. The contract requires code and tests to start a session, so the "Drop code" tab has a second box for the failing test.
- Switched `APP_MODULE` to `gateway.main:app`, deleted `deploy/placeholder.py` and retested the full flow in the Docker image.
- Delivered T9, T10 and the switch in one PR with one commit per task, to get a single review round before the deadline.
- Reviewed PR #4 (ApiProvider) as second reviewer: approved with three remarks (uncapped Retry-After, no tests for the new behaviors, key now required at construction). Reviews done so far: 3 of the 6 required.
- AI use 3: used AI to draft the HTML, CSS and JavaScript of the interface and the `/chat` client code from my figma template and Solange's contract. I tested the full flow in the Docker image and adapted the code.
- Next: check the published image after the merge and prepare the v0.3 tasks (interface ready for the pilot, stable continuous delivery).
