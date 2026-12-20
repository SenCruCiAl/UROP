# Putting SurgiFlow online for free

Three free services do the work, so your laptop can be off:

| Service | Think of it as | What it keeps |
|---|---|---|
| Neon | the filing cabinet | accounts, results, simulation files |
| Render | the receptionist | checks sign-ins and hands out files |
| GitHub | the shelf | the code, and later the installer |

## Step 1: Make the filing cabinet (Neon)
1. Open https://neon.com and click **Sign up**. Choose **Continue with GitHub**.
2. Create a project. Name: `surgiflow`. Region: **Singapore**. Leave the rest as it is.
3. Click **Connect**. A long line appears that starts with `postgresql://`. Click **Copy**.

That line is a password. Never send it to anyone, put it in a chat, or show it in a screenshot.

## Step 2: Fill it (your laptop)
1. Open the `Code` folder and double-click **Publish Online**.
2. Right-click in the black window to paste the line, then press Enter.
3. Wait for **Done. Everything is online.**

## Step 3: Start the receptionist (Render)
The file `render.yaml` must be on GitHub's `main` branch first.
1. Open https://render.com and sign up with GitHub.
2. Click **New**, then **Blueprint**. Connect GitHub and pick the **UROP** repository.
3. It asks for `SF_DATABASE_URL`. Paste the same line from Neon (in Neon, click **Connect** and copy it again).
4. Check that the plan says **Free**, then click **Apply** or **Deploy**. The first start takes several minutes.
5. Open **surgiflow-api** and copy its web address. It ends in `.onrender.com`. This one is not secret.
6. Open that address with `/readyz` added to the end. It should show `{"status":"ready"}`.

## Step 4: Make the installer
Put the Render address in `Code/app-core/config/surgiflow.defaults.json`, then run `npm run dist` in `Code/app-core`.
The installer appears in `Code/app-core/release`. Share that file. Everyone needs this new installer once.

## Later: updates
- **New or changed simulation:** give it a new version number, then double-click **Publish Online** again.
- **Change to the app itself:** build a new installer and share it.
- **Change to the server:** push to `main`; Render updates itself.

## Good to know
- After 15 quiet minutes the server sleeps. The next sign-in takes about a minute. The app waits and says so.
- The online accounts use the emails and passwords in `Code/backend/.env` (the `SF_SEED_` lines).
- Results saved earlier on your laptop are not copied online.
- If the Neon line is ever leaked: reset the password in Neon, change `SF_DATABASE_URL` in Render, and empty
  `Code/backend/.secrets/cloud_database_url.txt` before running **Publish Online** again.
