# TrendiMovies — Operations

## Deploying

**Auto-deploy:** push to `main` triggers
`.github/workflows/deploy.yml`. The workflow tars the source
(excluding secrets, dist, node_modules, and old-build folders), scp's it
to the server with the locked deploy key, and runs
`/usr/local/bin/trendimovies-install` which:

1. Snapshots `/var/www/trendimovies/` (source files only) to
   `/var/www/trendimovies.backup/`
2. Rsyncs the new source into webroot, preserving `.env`, `dist/`,
   `dist.prev/`, `node_modules/`, `.cache/`, `.astro/`, the
   `*_backup`/`*_old_backup` folders, `*.bak*` files,
   `public/images/posters/`, and `AGENTS.md` / `DOCS/` / `.github/`
   (these three are excluded from the deploy tarball by design, and
   until 2026-08-25 that meant this same rsync silently deleted them
   from the live checkout on every code deploy -- see ARCHITECTURE.md)
3. Runs `npm ci` only if `package*.json` changed
4. Builds with `astro build --outDir <tempdir>` (~80s build time)
5. Atomic swap: `mv dist dist.prev && mv <tempdir> dist`
6. `pm2 reload trendimovies-astro --update-env`

**Docs-only commits skip the deploy** — workflow has
`paths-ignore: ['**.md', 'DOCS/**']`.
If documentation must also exist in the live source checkout, use the
documentation-only procedure in `WORKSPACE_SYNC.md`. Fast-forward the live Git
checkout after preserving conflicts; do not rebuild or restart the application.

Watch a deploy: https://github.com/xboggg/trendimovies-com/actions

**Status 2026-10-26 -- repaired.** From at least 2026-10-15 every run failed. The cause: the stored deploy
settings still pointed at the OLD server from before the site moved. Each push copied the source there and the
build then failed (`Cannot find module 'astro/config'`: no dependencies, and the live site is not on that server).
The live site was never affected. Fixed on 2026-10-26 by setting up the same deploy path on the production server:
the deploy user with the same numeric id as the file owner, the two deploy scripts, the restricted deploy key,
and the host setting in GitHub. A manual run succeeded, and the next push (commit 9f069d5) deployed by itself.

Things to know:

- The install step's file sync protects `.well-known`, `dist.prev.old`, `public/docs` and every `*.md` file. The
  tarball leaves out all `.md` files, so without that last rule the sync deleted nested ones (it removed
  `scripts/hero-focus/README.md` from the live folder on the first run; restored from git).
- To test the pipeline without a code push, use "Run workflow" (it is `workflow_dispatch`) on the Deploy workflow.
- A failed build leaves the old build running: the script fails before the swap.
- Test risky changes first: build into a throw-away folder as the deploy user and run it on a spare port.
- If a deploy ever has to be done by hand, build in the checkout, restart `trendimovies-astro`, then confirm the
  process on the web port is the one PM2 tracks and that the home page, `/app` and `/api/app/home` return 200.

**Manual deploy (server SSH):**
```bash
cd /var/www/trendimovies
git pull                                 # if syncing via git
npm ci                                   # if deps changed
NEWDIST=$(mktemp -d -p . .dist-build.XXX)
chown trendimovies:trendimovies $NEWDIST
chmod 755 $NEWDIST
sudo -u trendimovies npx astro build --outDir $NEWDIST
mv dist dist.prev
mv $NEWDIST dist
pm2 reload trendimovies-astro --update-env
```

**Rolling back the LAST deploy:**
```bash
cd /var/www/trendimovies
[ -d dist.prev ] || { echo 'no dist.prev'; exit 1; }
mv dist dist.failed
mv dist.prev dist
pm2 reload trendimovies-astro --update-env
```

## Service control

```bash
pm2 list                              # all PM2 processes
pm2 show trendimovies-astro           # detailed view
pm2 logs trendimovies-astro           # tail
pm2 logs trendimovies-astro --err     # errors only
pm2 reload trendimovies-astro --update-env  # zero-ish-downtime
pm2 restart trendimovies-astro        # hard restart
```

## nginx

Live vhost: `/etc/nginx/sites-enabled/trendimovies`

After changes:
```bash
nginx -t              # validate first
systemctl reload nginx
```

## Secrets

Server file: `/var/www/trendimovies/.env` (chmod 600, owned trendimovies)

Required keys:
- `PUBLIC_SUPABASE_URL`     — embedded in client bundle (NOT secret)
- `PUBLIC_SUPABASE_ANON_KEY`— embedded in client bundle (NOT secret)
- `TMDB_API_KEY`            — server-only
- `ADMIN_PASSWORD_HASH`     — bcrypt hash of admin password
- `ADMIN_SESSION_SECRET`    — HMAC secret for admin session cookies
- `ACQUIRER_TOKEN`          — key our own programs send as `X-Acquirer-Token`
- `PORT=3000`
- `HOST=127.0.0.1`

Rotating `ADMIN_SESSION_SECRET` invalidates all admin sessions
immediately — admin must re-login.

## What is private (locked 26 Dec 2026)

| Address | Who can open it |
|---------|-----------------|
| `GET /api/requests` (list and search) | admin login, or header `X-Acquirer-Token` |
| `PATCH /api/requests` | admin login, or header `X-Acquirer-Token` |
| `DELETE /api/requests` | admin login |
| `POST /api/requests` (visitor form, bot) | everyone |
| `/api/admin/*` except `login` and `logout` | admin login |
| `/api/acquirer/*` | header `X-Acquirer-Token` |
| `/blog/<slug>?preview=1`, `/review/<slug>?preview=1` | drafts only with the admin login |
| `/guides-preview` | admin login |
| `/docs/*.txt`, `/tm-player-test.html`, any `.bak` file | nobody (nginx 404) |
| `/docs/TrendiMovies_Manual.pdf` (visitors' bot guide) | everyone |

The static files are blocked by nginx because they are served before the
site's code runs. The rules are in
[nginx/private-paths.conf](nginx/private-paths.conf).

**Two of our programs read the request list with the key:** the bot's
notification checker (tells people their request is ready) and the
acquirer. If `ACQUIRER_TOKEN` changes, change it for both of them too and
restart the site, or those messages stop. Where each one keeps the key is
in the private server runbook, not here (this repository is public).

**Never open `/api/admin/cache` on the live site.** It reads the
whole cache folder in one go and freezes the site for everybody.

## Database

Trendimovies catalog lives in **the self-hosted Supabase Postgres** on
the same box, accessed via the connection string in `.env`.

```bash
# psql shell into the catalog
docker exec -it supabase-db psql -U postgres -d postgres

# Schema is in the `public` schema; key tables: movies, tv_shows,
# series_episodes, downloads, requests, events
```

### Row view `recent_episode_series` (changed 2026-10-27)

Feeds the "New Episodes This Week" row on the home page, `/series/new-episodes` and the Telegram Mini App. One row per series that had a file
added in the last 7 days. `episode_number` / `season_number` are the HIGHEST episode that received a file in that window; `latest_added` is the time of
the newest file and still drives the order. (Before: the episode whose file was added last, which showed a lower number whenever older episodes were
linked in a batch.) Same columns and types as before, so nothing that reads it needs a change. To undo, run the saved rollback statement (the
private runbook has its location). After replacing a view, run `NOTIFY pgrst, 'reload schema'`.

## Telegram bot integration

The bot stream service lives on a separate box (38.242.195.0:8765).
nginx on 144 proxies `/tgstream/*` there. If `/tgstream/*` returns
connection-refused, check the bot service on 38:

```bash
ssh root@38.242.195.0
systemctl status trendimovies-tg-api
```

Download-link auditing, safe inactive-link deletion, series quality handling,
and interactive bot verification are documented in
`DOWNLOAD_LINK_OPERATIONS.md`.

## Backups

Daily at 02:00 UTC, `/opt/trendimovies/backup/backup.sh` uploads:

- `gdrive:144-main/daily/trendimovies-DATE.tar.gz` — full source +
  public + scripts (no node_modules, no dist, no dist_backup_*)
- `gdrive:databases/144-main/DATE/postgres-DATE.dump` — Supabase
  Postgres including the catalog schema
- `gdrive:144-main/daily/trendimovies-deploy-scripts-DATE.tar.gz` —
  install + gate scripts

Retention: daily 5d, weekly 14d, monthly 60d, DB-only 30d.

Watch backup log: `tail -f /var/log/trendimovies-backup.log`

## Monitoring

```bash
pm2 logs trendimovies-astro --err --lines 500
journalctl -u nginx -n 100 --since "1 hour ago"
journalctl -t trendimovies-deploy --since "1 day ago"  # SSH gate rejections
df -h                # disk full breaks builds
free -h              # `astro build` can need ~1GB during prerender
```

The deploy key is restricted via `/usr/local/bin/trendimovies-deploy`.
Any rejected commands log to syslog with tag `trendimovies-deploy`.

## Background jobs (cron)

The site relies on a large `root` crontab on 144 (`crontab -l`). The
heaviest job is the **nightly deep assignment**:

```cron
0 4 * * * nice -n 19 ionice -c 3 timeout -k 60 3h /opt/trendimovies/bot/run_cron.sh deep ...
```

`run_cron.sh deep` → `trendimovies_cron.py deep` runs
`auto_assign_episodes(file_limit=None)` over **every** file (no LIMIT)
to seed any missing TMDB seasons/episodes. Two guards keep it from
running away (added 2026-06-11, see DISASTER_RECOVERY.md):

- **`timeout -k 60 3h`** in the cron line — hard 3h ceiling. `run_cron.sh`
  ends with `exec python3 …` so the timeout signal reaches Python (not
  just the wrapper shell).
- **`_TMDB_NO_SEASON_CACHE`** in `trendimovies_cron.py` — once TMDB
  returns no data for a `(series, season)`, it's never re-queried that
  run. Without this, the deep pass re-hit the TMDB API thousands of
  times for the same missing seasons.

Other jobs with their own page: the weekend box office ([BOX_OFFICE.md](BOX_OFFICE.md)) and the news
collector, channel poster and channel cards ([NEWS_DESK.md](NEWS_DESK.md)).

## Troubleshooting

### The site opens for everyone except one person

The server's automatic protection has probably blocked that person's address. A plain command-line request
(such as `curl`) to the public site is enough to cause it, and the block can last days. Removing a block and the
never-block list are described in the private runbook. A home address can change; the list then needs the new one.

### Site intermittently unreachable / `ERR_CONNECTION_TIMED_OUT`

This is almost always **server CPU overload, not the Astro code.** A
connection *timeout* (vs. a 500 / broken page) means the server couldn't
answer in time. Diagnose in order:

```bash
ssh root@57.131.157.245

# 1. Is it the CODE or the SERVER? If this is a fast 200, the app is
#    fine and the problem is server load, NOT the website.
curl -s -o /dev/null -w "astro %{http_code} %{time_total}s\n" http://127.0.0.1:3000/

# 2. Is the box overloaded? load >> nproc (6 cores) = overload.
uptime
nproc

# 3. Who's eating the CPU?
ps -eo pid,user,%cpu,etime,cmd --sort=-%cpu | head -10
```

**Most common cause — a stuck `deep` cron** (a daily job pinning CPU for
hours). If you see `trendimovies_cron.py deep` with a multi-hour ELAPSED:

```bash
# Kill the whole tree (the run_cron.sh wrapper AND the python child)
pkill -TERM -f 'run_cron.sh deep'; pkill -TERM -f 'trendimovies_cron.py deep'
# verify it's gone, then watch load fall over the next few minutes
ps -eo pid,etime,cmd | grep -E 'run_cron.sh deep|cron.py deep' | grep -v grep
uptime
```

Killing it is safe — it's background data enrichment, not the website.
Load average is a trailing 1/5/15-min metric, so it falls gradually.

Confirm what nginx is actually failing on:

```bash
# upstream timeouts to the Astro app (port 3000) = the box was too busy
grep 'upstream timed out.*127.0.0.1:3000' /var/log/nginx/error.log | tail
```

**If timeouts persist with NO runaway job**, the box has simply outgrown
its hardware. The 4 Telegram streaming workers (ports 8765–8768,
`tgstream_pool`) each peg ~1 core under genuine streaming load, and 144
co-hosts TechTrendi, TrendiCars, news bots, and Supabase/logflare. The
real fix is then **more CPU cores** or **moving streaming to the
dedicated box (38.242.195.0)** as originally architected — not a code
change.

To test the public site past Cloudflare's bot block, send the trusted
monitor UA: `-H 'User-Agent: TrendiOps-Monitor/1.0 (b0c1ef67b9618b2b)'`.

## "&" and "and" in searches

Every title search treats "&" and "and" as the same word. The rule lives only
in `src/lib/same-words.ts`; our own catalogue is searched through
`src/lib/local-search.ts`. Searches with neither word behave as before.
Check: `node --test scripts/ops/test-same-words.mjs` (it also fails when a new
title search is written without the rule). A request is linked to the other
spelling only when it has a year and exactly one title fits.
