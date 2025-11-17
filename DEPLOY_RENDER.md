# Deploying PRISM to Render (Docker-based)

This document is a checklist for deploying the PRISM app (NiceGUI + FastAPI + SQLite) to Render using the existing Dockerfile.

## 1. Prerequisites

- PRISM repository is pushed to GitHub:
  - Example: `https://github.com/Ryota-YAMAOKA-1024/PRISM`
- Dockerfile is present at the repo root and already works locally:
  - `docker build -t prism-app .`
  - `docker run --rm -p 8080:8080 prism-app`
- `.env` exists locally but is **NOT** committed to Git (ignored in `.gitignore`).

## 2. Render: create a new Web Service

1. Go to https://dashboard.render.com and log in.
2. Click **"New" → "Web Service"**.
3. Choose **"Build and deploy from a Git repository"**.
4. Connect your GitHub account if needed.
5. Select the `PRISM` repository.

## 3. Render service settings

When Render asks for service settings, configure roughly like this:

- **Name**: `prism` (or any name you like)
- **Environment**: `Docker`
- **Region**: choose a nearby region (e.g., Singapore)
- **Branch**: `main`
- **Root directory**: `/` (use repo root)
- **Dockerfile path**: `Dockerfile`
- **Build Command**: (leave default for Docker)
- **Start Command**: (leave default, since Dockerfile already defines CMD)

Render will build the Docker image using the existing `Dockerfile`, which runs:

- `python app/main.py` (NiceGUI app on port 8080)

## 4. Environment variables on Render

In the Render Web Service settings, open the **Environment** section and add these env vars:

- `SECRET_KEY`:
  - Use a long random hex string.
  - It does NOT need to match local `.env`, but it must be non-empty.

- `DEBUG`:
  - `False`

- `DATABASE_URL`:
  - For a first simple deploy you can keep using SQLite:
  - `sqlite:///prism.db`
  - Note: with Docker ephemeral disks, PRISM data may reset on redeploy. For a more durable setup later, switch to a managed database.

Do **NOT** upload `.env` itself. Only copy values manually into Render.

## 5. Exposed port

- PRISM (NiceGUI) listens on port `8080` in the container:
  - `ui.run(..., host="0.0.0.0", port=8080)`
- Render will automatically route HTTP traffic to that internal port.
- No extra port configuration is needed in the Dockerfile.

## 6. First deploy and test

1. Click **Create Web Service** (or **Save & Deploy**) on Render.
2. Wait for the build and deploy to finish.
3. Once the service is live, click the URL shown by Render, e.g.:

   - `https://prism.onrender.com` (example only)

4. You should see the PRISM login screen.
5. Log in with the existing dummy users:

   - User: `Ray`, Passcode: `raypass`
   - User: `Reflection`, Passcode: `refpass`

If the page loads and you can create Rays/Reflections, the web deployment is successful.

## 7. Notes and next steps

- Current deployment uses SQLite on ephemeral disk. Data may be lost on redeploy, restart, or scaling events.
- For a more durable setup, consider:
  - Moving to a managed PostgreSQL database on Render.
  - Migrating the schema from SQLite to Postgres (future work).
- Until then, this setup is fine for private, experimental, or demo use.

---
