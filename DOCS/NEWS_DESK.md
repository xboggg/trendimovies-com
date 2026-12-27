# News desk

The film and TV news section: `/news`, `/news/<slug>`, the home page news block, and the review screen at `/admin/news`.

Server paths and credentials are kept in the private runbook, not here.

## How a story gets published

1. A scheduled collector picks up leads and looks for a real report from an established outlet. A lead is only a lead: its text and pictures are not copied.
2. It writes a short original item, credits and links the source, and adds a picture.
3. The item waits as a draft. The editor publishes it with two taps. Automatic publishing is a switch and is off by default.

There is no delete action. Reject can be undone.

## Pictures, in order of preference

TMDB backdrop, official trailer picture, TMDB photo of the main person, topic tile. Covers are upgraded when a film picture becomes available. The editor can pick another picture on the review screen.

## Catch-up and pasted posts

- Catch-up items keep their original date and stay drafts until published.
- The editor can paste a post on the review screen. It follows the same source check and always becomes a draft.

## Telegram news channel

The channel is **Cine Republic**, [@cinerepublic](https://t.me/cinerepublic), opened in December 2026 after the earlier channel was closed by Telegram. It is for news and guides only: no movie files, and no links to files or to bots, groups or channels that share them.

Newly published news stories and blog posts are sent to it as a picture, headline, short summary and site link. Automatic cards are posted too (next section).

- Connect and switch on or off in `/admin/news`. The bot token is saved on the server only and is never shown again.
- Only items published after posting was switched on, and within the last 6 hours, are sent.
- A daily limit, one post at a time, at least 20 minutes apart. The limit is a setting (3 a day since December 2026; 8 if nothing is set).
- News items need a picture and a source; blog posts need a picture. Titles on the takedown list are never posted.
- A post that uses a TMDB picture credits TMDB.

## Automatic cards

`compare_poster.py` makes a picture card with a caption and posts it **without an approval step** (the owner's choice, so that a busy day never means an empty channel). The strict checks below take the place of approval. Times are Ghana time (UTC); a second try runs 30 minutes later.

| When | Card |
|------|------|
| Every day, 9 am | Birthday of a well-known actor or actress. No card on days without one. |
| Monday, 7 pm | Weekend box office: the top 10 |
| Wednesday, 7 pm | A director's or star's films, ranked |
| Friday, 7 pm | One film against another |
| Saturday, 7 pm | Box office of a film series or a year |

A topic that fails a check is dropped and the next one is tried:

- Worldwide box office totals must agree in TMDB and Wikipedia within 5%, in the same order.
- The Monday card reads the confirmed top 10 saved for the website, so the two always match (see [BOX_OFFICE.md](BOX_OFFICE.md)). A film backed by one report has a `*`. Without a confirmed top 10 it makes a shorter list of 3 to 5 films that two reports confirm, or a different box office card.
- Critics' scores are Rotten Tomatoes scores read through OMDb. If one film has none, viewer scores are used.
- Birthdays: living adults only, and Wikidata and TMDB must give the same date.
- No film on the takedown list, no repeated topic, no film again too soon.
- At most one birthday and one evening card a day. If Telegram's answer is lost, the card is not sent again.

The owner gets a private Telegram message for each card sent, a failed send, or an evening with no card.

**Looks.** `card_looks.py` writes the card as HTML and `card_shot.py` turns it into a 1080x1350 picture with a browser that runs as an unprivileged user. If the browser fails, a simpler drawn card is used (birthdays are skipped). Every card shows "Telegram: @cinerepublic", its sources and "Images: TMDB".

**Switches.** Turning the channel off in `/admin/news` also stops the cards. The cards have their own switch file too, which names the channel. After changing the channel, change it there as well, or the cards stay off.

**Testing.** `compare_poster.py --dry-run --kind weekend --date 2026-12-28 --out DIR` saves the picture and posts nothing. Kinds: `box`, `ranked`, `versus`, `weekend`, `birthday`. Test with cron's bare environment (`env -i PATH=/usr/bin:/bin`); a missing `PATH` entry broke the first version.

**Data terms.** The TMDB and OMDb access used here is for non-commercial use. Review this before the channel earns money.

## Visit tracking for channel links

Channel links carry `utm_source=telegram&utm_medium=channel`. On such a landing the tracking script in `src/layouts/BaseLayout.astro` saves the visit's `referrer` as `Telegram channel (news)`, `Telegram channel (blog)` or `Telegram channel`. Other visits keep the browser's referrer. Only the landing page is labelled.

The Telegram section of `/admin/news` shows "Visits from the channel: today / last 7 days". It counts distinct sessions among labelled, non-bot rows (the day is the UTC day, which is Ghana time). It is loaded separately (`?tgvisits=1`) and cached for a minute because the visits table is large.

## Database

`news_items` (private), `news_public` (published items only, the only one public pages read), `news_leads` (private), `tg_posts` (private), `tg_compare_posts` (private, one row per card). The SQL is in `scripts/ops/news-desk/`.

## Code

- Collector, channel poster, cards and the box office job: `scripts/ops/news-desk/` (copies of what runs on the server; a push does not install them)
- Site: `src/lib/news.ts`, `src/lib/news-store.ts`, `src/pages/api/admin/news.ts`, `src/components/admin/NewsManager.svelte`, `src/pages/news/`

## Home page block

`src/components/NewsHomeSection.astro`. The newest story is the big one and stays still. Under it, six stories take turns, three at a time: every 5 seconds one slides in at the top and the bottom one leaves.

- No two stories in the block share a picture. A story with a picture already used is skipped here (it is still on `/news`).
- It waits while a finger is on the list (and 6 seconds after), while a mouse is over it, during keyboard focus, when scrolled out of view and when the tab is hidden.
- With "reduce motion" on, all six show in a still list.
- Every row has the same height, so the page under the block never moves. All links are in the page HTML.

## Comments

News stories use the site's shared comment box (`src/components/Comments.svelte`, `/api/comments`, table `review_comments` with `content_type='news'`). The story page shows the number of visible comments near the top.

- No login needed. Comments with links, strong language or obvious spam are held as `pending`. The word filter is mainly English.
- A comment on a news story that is not published is refused.
- Every new comment, on any page type, sends the owner a private Telegram alert (`src/lib/comment-alert.ts`), at most 20 an hour. Visitor text is sent as plain text in a JSON body. Do not send visitor text through a shell alert script.
- Approve, reply and delete are in `/admin/reviews`, Comments tab. Approve and delete use the private database login (`src/lib/comments-admin.ts`) because the public role may only read and add comments. Until 2026-11-26 both buttons failed with "permission denied" and showed no error.
