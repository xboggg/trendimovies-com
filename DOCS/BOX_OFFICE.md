# Weekend box office

The `/box-office` page, the box office tab on the home page and the Monday card on Telegram show the same list: the top 10 films of the weekend in the US and Canada. **Always 10 films** (owner's rule).

## Where the figures come from

`scripts/ops/news-desk/box_office_page.py` reads two published reports with plain code, no AI:

- The Associated Press top 10, as published by ABC News.
- Deadline's Sunday chart. Friday, Saturday and Sunday must add up to the weekend figure.

The week is saved only when both reports give all 10 films the same weekend figure within 5%.

The last try on Monday (`--final`) may accept places 6 to 10 from one report. The page and the card mark those films. If the list still cannot be confirmed, the last saved top 10 stays on the page and the owner gets a Telegram alert.

**Do not go back to The Numbers or Box Office Mojo.** Their terms forbid automatic copying. `scripts/sync-box-office.js` is retired for that reason.

## Timetable

Sunday evening twice, Monday three times, then the `--final` try on Monday before the 7 pm (Ghana time) Telegram card. Keep the final try earlier than the card.

## Data

Table `box_office_weekly`, one row per film and week. The column `sources` (migration `scripts/migrations/004_box_office_sources.sql`) lists the reports behind each figure. Rows with an empty `sources` are old ones from The Numbers: they are hidden from the site, not deleted. Any new query must filter on `sources` not being empty.

When there is no running total, the page shows "New" or "Opening weekend".

## Testing

`box_office_page.py --dry-run` prints the list and saves nothing. `--sunday YYYY-MM-DD` picks another weekend; the reports drop out of the feeds after a few days.

## Code

- Job: `scripts/ops/news-desk/box_office_page.py` (uses helpers from `compare_poster.py`)
- Page: `src/pages/box-office.astro`
- Home page tab: `src/pages/index.astro`, `src/components/FeaturedSection.svelte`
- Monday card: see "Automatic cards" in [NEWS_DESK.md](NEWS_DESK.md)
