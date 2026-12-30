# Deployment: Vercel (frontend) + Render (backend)

The site has two parts that must both be online:

| Part | Where | What needs it |
|---|---|---|
| Next.js frontend (`frontend/`) | Vercel | everything |
| FastAPI backend + PostgreSQL (`backend/`) | Render, from `render.yaml` | Water Quality, admin sign-in and uploads, live climate datasets |

Without the backend, the Water Quality page shows "service could not be
reached" and admin sign-in fails. The climate pages keep working from the
bundled files.

## 1. Backend on Render (one time)

1. Push this repository to GitHub (Render deploys from it).
2. In Render: **New → Blueprint**, pick the repository. Render reads
   `render.yaml` and proposes a web service `wetlands-api` and a database
   `wetlands-db`.
3. Fill in the three secret values it asks for:
   - `INITIAL_ADMIN_PASSWORD`: the first admin password (user `admin`). It
     must be changed at first sign-in.
   - `COPERNICUS_CLIENT_ID` and `COPERNICUS_CLIENT_SECRET`: the Copernicus
     Data Space OAuth client (same values as in `backend/.env`).
4. **Apply**. The first build takes several minutes. When it is live, open
   `https://<service>.onrender.com/health`: it should show `{"status":"ok"}`.
   On first start the backend loads the four bundled climate datasets into
   the database.
5. If the Vercel address is not `https://wetlands-evr1.vercel.app`, change
   `CORS_ORIGINS` on the service (Environment tab), e.g.
   `["https://your-site.vercel.app"]`.

## 2. Point Vercel at the backend (one time)

In the Vercel project → **Settings → Environment Variables** (Production):

| Name | Value |
|---|---|
| `API_URL` | `https://<service>.onrender.com` |
| `NEXT_PUBLIC_API_URL` | `https://<service>.onrender.com` |

No trailing slash. Then **Deployments → Redeploy** the latest deployment once.
`NEXT_PUBLIC_API_URL` is built into the browser code, so this one redeploy
is needed. After that, nothing needs redeploying for data.

## 3. Check

- `/water-quality?site=2534`: no red banner. Choosing an index loads a map and a
  time series. The first time a site and index is analysed it can take 1–3
  minutes (Sentinel Hub processing). After that the result comes from the
  cache (kept 7 days, in the database).
- `/admin/login`: sign in as `admin` with the initial password, then set a new
  one.

## Publishing data (no redeploy)

Admin → **Upload dataset** → choose the theme, what the file contains, and a
`.csv` or `.json` file → **Upload and validate**.

- **New or corrected years only** (default): e.g. a file with just the 2026
  rows. It is added to the data already published: earlier years are kept,
  values for a site and year in the file replace the published ones, and an
  empty cell leaves the published value unchanged.
- **The complete dataset**: the file replaces everything published for the
  theme.
 A valid file is published and shown on the public
theme, Analysis and Datasets pages straight away. Rejected files list their
problems and change nothing. **Datasets** lists every version and can publish
an older one (rollback) or unpublish.

CSV layout (the same as the public CSV download, so a downloaded file can be
edited and uploaded again):

```
ramsar_site_id,site_name,state,year,hw_events (events/year),hw_days (days/year)
2441,Lonar Lake,Maharashtra,2024,2,9
```

Site name and state columns are optional and ignored. An empty cell is a
missing value. Labels, descriptions, source and baseline are kept from the
version currently published unless typed in the upload form.

## Free-plan limits to know

- **Render free web service** sleeps after 15 minutes without traffic. The
  next visitor waits about a minute while it wakes. The Starter plan avoids
  this.
- **Render free PostgreSQL** expires 30 days after creation. Uploaded datasets
  and admin accounts live there, so before then upgrade it (Basic) or point
  `DATABASE_URL` at another PostgreSQL (e.g. Neon).
- **Copernicus free account:** Sentinel Hub limits processing per minute and
  per month. One water-quality time series uses dozens of requests, so the
  first analysis of a site is slow, and heavy use can exhaust the monthly
  quota. Results are cached for 7 days to limit this.
