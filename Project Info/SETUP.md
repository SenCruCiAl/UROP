# Run SurgiFlow locally (Windows)

Runs the whole app on one Windows PC: the backend in Docker, the six simulations published to it, the Unity
player built from source, and the Electron desktop app. All commands are PowerShell, run from the repo root unless
a step says otherwise. Takes about an hour, most of it Unity's first import and build.

## 1. Install the tools

| Tool | Version | Get it |
|---|---|---|
| Git | any recent | https://git-scm.com/download/win |
| Docker Desktop | any recent, running | https://www.docker.com/products/docker-desktop/ |
| Node.js | 22 or newer | https://nodejs.org |
| uv (runs the Python helper scripts) | any recent | `winget install astral-sh.uv` |
| Unity Hub + Unity **6000.6.4f1** | with **Windows Build Support** | https://unity.com/download, then Hub > Installs > Install Editor > Archive |

Sign in to Unity Hub once so the Editor has a licence (Unity Personal is fine). Open a new PowerShell window after
installing so the tools are on PATH, then check:

```powershell
git --version; docker --version; node --version; uv --version
```

## 2. Get the code

```powershell
git lfs install
git clone https://github.com/SenCruCiAl/UROP.git
cd UROP
```

## 3. Create a signing key

Packages are signed by the backend and checked by the desktop app, so both halves of one key pair are needed.
This makes a new pair and puts the public half where the desktop app reads it.

```powershell
cd Code\backend
uv run --no-project --with cryptography python -m scripts.gen_signing_key .secrets\manifest_signing_key.pem .secrets\manifest_signing_key.pub.pem
Copy-Item -Force .secrets\manifest_signing_key.pub.pem ..\app-core\config\package-signing-public.pem
cd ..\..
```

## 4. Configure and start the backend

Create `Code\backend\.env` from the example with random passwords. In the first line, replace the two `CHANGE_ME`
values with the email and password (12+ characters) you will log in with.

```powershell
$adminEmail = "CHANGE_ME_admin@example.test"; $adminPassword = "CHANGE_ME_at_least_12_chars"
function New-Secret { -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 40 | ForEach-Object { [char]$_ }) }
$envText = (Get-Content Code\backend\.env.example) `
  -replace '^POSTGRES_PASSWORD=.*', "POSTGRES_PASSWORD=$(New-Secret)" `
  -replace '^REDIS_PASSWORD=.*', "REDIS_PASSWORD=$(New-Secret)" `
  -replace '^SF_JWT_SECRET=.*', "SF_JWT_SECRET=$(New-Secret)" `
  -replace '^SF_SEED_ADMIN_EMAIL=.*', "SF_SEED_ADMIN_EMAIL=$adminEmail" `
  -replace '^SF_SEED_ADMIN_PASSWORD=.*', "SF_SEED_ADMIN_PASSWORD=$adminPassword"
[IO.File]::WriteAllText("$PWD\Code\backend\.env", (($envText + "API_HOST_PORT=8010") -join "`n") + "`n")
```

Start the stack (the first run downloads and builds images, a few minutes), then create the admin account and the
simulation catalogue:

```powershell
cd Code\backend
docker compose up -d --build
docker compose exec api python -m scripts.seed_dev
cd ..\..
```

Check the API answers (any response without an error means it is up):

```powershell
Invoke-RestMethod http://127.0.0.1:8010/readyz
```

## 5. Publish the six simulations to the backend

Uploads each package in `Simulations\packages\`, waits for the worker to sign it, and checks the signature with the public key.
It logs in with the admin account from `Code\backend\.env`. Safe to re-run.

```powershell
Get-ChildItem Simulations\packages -Directory | ForEach-Object {
  uv run --no-project --with cryptography python Code\tools\e2e\publish_package.py $_.FullName --api http://127.0.0.1:8010/api/v1
}
```

## 6. Build the Unity player

Unity must not have the project open. This closes by itself when done (several minutes the first time).

```powershell
& "C:\Program Files\Unity\Hub\Editor\6000.6.4f1\Editor\Unity.exe" -batchmode -quit -projectPath "$PWD\Simulations\unity\SurgiFlowDST" -executeMethod SurgiFlow.Runtime.Editor.RuntimeSceneBuilder.BuildPlayerBatch -logFile "$PWD\Simulations\unity\runtime-build.log" | Out-Null
Test-Path Simulations\unity\SurgiFlowDST\Builds\Runtime\SurgiFlowRuntime.exe
```

The last line must print `True`. If not, read `Simulations\unity\runtime-build.log`. If Unity is installed elsewhere, find
`Unity.exe` via Unity Hub > Installs > gear icon > Show in Explorer, and use that path.

## 7. Build the web UI and set up the desktop app

```powershell
cd Code\frontend
npm install
$env:VITE_API_BASE_URL = "http://127.0.0.1:8010"; npm run build; Remove-Item Env:VITE_API_BASE_URL
cd ..\app-core
npm install
New-Item -ItemType Directory -Force .userdata | Out-Null
$config = @{
  apiBaseUrl     = "http://127.0.0.1:8010/api/v1"
  runtimePath    = (Resolve-Path ..\..\Simulations\unity\SurgiFlowDST\Builds\Runtime\SurgiFlowRuntime.exe).Path
  runtimeVersion = "0.1.0"
  settings       = @{ quality = "high"; locale = "en"; reducedMotion = $false }
} | ConvertTo-Json
[IO.File]::WriteAllText("$PWD\.userdata\surgiflow.config.json", $config)
cd ..\..
```

## 8. Run it

Double-click **`SurgiFlow Desktop App.cmd`** in the `Code` folder, or run:

```powershell
cmd /c "Code\SurgiFlow Desktop App.cmd"
```

Log in with the admin email and password from step 4. Open **Simulations**, pick one, click **Install**, then
**Start**. The Unity window opens with the steps on the left and "How to use" on the right. Click a tool in the tray,
click on the blue TARGET to set it down, then hold W to push in or S to pull out.

## Everyday use and troubleshooting

| Situation | What to do |
|---|---|
| Next time | Double-click `SurgiFlow Desktop App.cmd` (it starts Docker Desktop and the backend if needed) |
| Stop the backend | `cd Code\backend; docker compose stop` |
| Reset all backend data | `cd Code\backend; docker compose down -v`, then repeat steps 4 and 5 |
| "Start" fails with a handshake timeout | Unity did not start within 60 s: click Start again; if it repeats, check `Player.log` in `%USERPROFILE%\AppData\LocalLow\DefaultCompany\SurgiFlowDST` |
| Install refused / signature error | The public key from step 3 is missing or the backend started before the key existed: redo step 3, run `cd Code\backend; docker compose up -d --force-recreate`, then step 5 |
| Login fails | Check `SF_SEED_ADMIN_*` in `Code\backend\.env`, then `cd Code\backend; docker compose up -d --force-recreate; docker compose exec api python -m scripts.seed_dev` |
| Just browse the UI (Node only) | `cd Code\frontend; npm install; npm run dev -- --mode mock`, open http://localhost:5173 (sample data; cannot launch simulations) |

All simulation content is draft and not clinically reviewed; scores are descriptive and do not show competence.
