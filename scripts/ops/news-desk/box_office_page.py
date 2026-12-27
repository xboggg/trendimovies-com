#!/usr/bin/env python3
"""Weekend top 10 for trendimovies.com/box-office, from two published reports.

The Associated Press list (read on ABC News) and Deadline's Sunday chart are read with plain code. A film counts as
confirmed when both give the same weekend figure within 5%. The week is saved only when all ten films are confirmed.
On the last try (--final) up to five films below fifth place may rest on one report; the page marks those.
Runs from cron on Sunday evening and Monday, the last time before the Telegram card (19:00 UTC), which shows the same list. Replaces scripts/sync-box-office.js, which copied The Numbers.

  --dry-run   show the result, save nothing        --sunday YYYY-MM-DD   another weekend
"""
import argparse, datetime, email.utils, re, sys
from bs4 import BeautifulSoup
import compare_poster as c

DEADLINE = 'https://deadline.com/v/film/box-office/feed/'
AP = 'https://abcnews.go.com/abcnews/entertainmentheadlines'
MONEY = r'\$\s?([\d.,]+)\s?(million|billion|M|K|B)?\b'
UNIT = {'million': 1e6, 'm': 1e6, 'billion': 1e9, 'b': 1e9, 'k': 1e3, '': 1}
SMALL = {'the', 'a', 'an', 'of', 'and', 'in', 'on', 'part', 'movie'}


def soup(url, kind='html.parser'):
    r = c.http.get(url, headers=c.WUA, timeout=25)
    r.raise_for_status()
    return BeautifulSoup(r.text, kind)


def lines(b, tags):
    return [re.sub(r'\s+', ' ', e.get_text(' ', strip=True)) for e in b.find_all(tags)]


def dollars(m):
    return float(m[1].rstrip('.,').replace(',', '')) * UNIT[(m[2] or '').lower()]


def after(label, t):
    m = re.search(label + r'\s*' + MONEY, t, re.I)
    return dollars(m) if m else None


def words(t):
    w = set(re.findall(r'[a-z0-9]+', t.lower().replace('’', '').replace("'", '')))
    return w - SMALL or w


def same_title(a, b):
    a, b = words(a), words(b)
    return a <= b or b <= a


def articles(feed, sunday, pattern):
    for it in soup(feed, 'xml').find_all('item'):
        day = email.utils.parsedate_to_datetime(it.pubDate.text).date()
        if -2 <= (day - sunday).days <= 1 and re.search(pattern, it.title.text, re.I):
            yield it.link.text.strip()


def read_ap(b):
    """[(title, dollars)] of the numbered list; empty unless it runs 1 to 10."""
    out = []
    for t in lines(b, ['p', 'li']):
        m = re.match(r'(\d+)\.\s*[“"](.+?),?[”"],?\s*' + MONEY + r'\.?$', t)
        if m and int(m[1]) == len(out) + 1:
            out.append((m[2].strip(' ,'), float(m[3].replace(',', '')) * UNIT[(m[4] or '').lower()]))
    return out if len(out) == 10 else []


def read_deadline(b):
    """[(title, dollars, total, week)] of the chart that has Sunday's figures; the days must add up to the weekend."""
    out = []
    for t in lines(b, ['li']):
        m = re.match(r'(.+?)\s*\([^()]*\)\s*[\d,]+\s', t)
        three = after('3-day', t)
        if not m or not three:
            continue
        days = [after(r'\b' + d, t) for d in ('Fri', 'Sat', 'Sun')]
        if None in days or abs(sum(days) - three) > max(0.03 * three, 6e4) or any(m[1] == x[0] for x in out):
            continue
        wk = re.search(r'Wk\s*(\d+)', t, re.I)
        longer = [dollars(x) for x in re.finditer(r'[4-7]-day\s*' + MONEY, t, re.I)]
        out.append((m[1], three, after('total', t) or max(longer, default=None), int(wk[1]) if wk else None))
    return sorted(out, key=lambda x: -x[1])[:10]


def find(feed, sunday, pattern, reader, name):
    best = []
    try:
        for url in articles(feed, sunday, pattern):
            got = reader(soup(url))
            if len(got) > len(best):
                best = got
    except Exception as e:
        c.log(f'{name} not read: {type(e).__name__}')
    c.log(f'{name}: {len(best)} films')
    return best


def on_tmdb(title, sunday):
    hits = [m for m in c.tmdb('/search/movie', query=title, region='US')['results']
            if c.released(m) and -10 <= (sunday - c.released(m)).days <= 400 and same_title(m['title'], title)]
    exact = [m for m in hits if c.norm(m['title']) == c.norm(title)]
    return max(exact or hits, key=lambda m: m['popularity'], default=None)


def build(ap, dl, sunday, final=False):
    """Ten rows, or None when they cannot be confirmed."""
    main = [(t, v, None, None) for t, v in ap] or dl
    if len(main) < 10:
        return None
    other, name = (dl, 'AP') if ap else ([], 'Deadline')
    extra = []
    rows = []
    for title, v, total, week in main:
        hit = next((d for d in other if same_title(d[0], title) and abs(d[1] - v) <= 0.05 * max(d[1], v)), None)
        rows.append(dict(title=title, gross=v, total=hit[2] if hit else total, week=hit[3] if hit else week,
                         sources=[name] + (['Deadline'] if hit else [])))
    if final and any(len(r['sources']) < 2 for r in rows):
        for outlet, text in c.weekend_reports(sunday):                      # Variety, THR and IndieWire as second reports
            if outlet != 'Deadline':
                try:
                    extra.append((outlet, c.read_weekend(text, sunday)))
                except Exception as e:
                    c.log(f'{outlet} not read: {type(e).__name__}')
    for r in rows:
        m = on_tmdb(r['title'], sunday)
        r.update(title=m['title'] if m else r['title'], tmdb_id=m and m['id'], poster=m and m['poster_path'])
        if len(r['sources']) < 2:
            r['sources'] += [o for o, d in extra if m and m['id'] in d and abs(d[m['id']] - r['gross']) <= 0.05 * r['gross']][:1]
    grosses = [r['gross'] for r in rows]
    if grosses != sorted(grosses, reverse=True) or any(r['total'] and r['total'] < 0.95 * r['gross'] for r in rows):
        c.log('order or totals look wrong')
        return None
    single = [i for i, r in enumerate(rows, 1) if len(r['sources']) < 2]
    if single and not (final and min(single) > 5):
        c.log(f'not confirmed yet: places {single}')
        return None
    return rows


def save(conn, rows, sunday):
    friday = sunday - datetime.timedelta(days=2)
    with conn, conn.cursor() as q:
        q.execute('DELETE FROM box_office_weekly WHERE week_start=%s AND sources IS NOT NULL', (friday,))
        for i, r in enumerate(rows, 1):
            q.execute('INSERT INTO box_office_weekly (week_start,week_end,rank,movie_title,tmdb_id,poster_path,three_day_gross,total_gross,'
                      'weeks_in_release,sources) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                      (friday, sunday, i, r['title'], r['tmdb_id'], r['poster'], r['gross'], r['total'], r['week'], ', '.join(r['sources'])))


def saved(conn, sunday):
    with conn, conn.cursor() as q:
        q.execute('SELECT count(*) FROM box_office_weekly WHERE week_end=%s AND sources IS NOT NULL', (sunday,))
        return q.fetchone()[0]


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--dry-run', action='store_true')
    a.add_argument('--final', action='store_true')
    a.add_argument('--sunday', type=datetime.date.fromisoformat)
    a = a.parse_args()
    today = datetime.datetime.now(datetime.timezone.utc).date()
    sunday = a.sunday or today - datetime.timedelta(days=(today.weekday() + 1) % 7)
    ap = find(AP, sunday, 'box office', read_ap, 'AP')
    dl = find(DEADLINE, sunday, r'box office|\$\d', read_deadline, 'Deadline')
    rows = build(ap, dl, sunday, a.final)
    for i, r in enumerate(rows or [], 1):
        c.log(f"{i}. {r['title']} | {r['gross']/1e6:g}M | total {r['total'] and r['total']/1e6} | week {r['week']} | {r['tmdb_id']} | {', '.join(r['sources'])}")
    if a.dry_run:
        return
    conn = c.tg.db()
    if rows:
        save(conn, rows, sunday)
        c.log(f'saved weekend ending {sunday}')
    elif a.final and not saved(conn, sunday):
        c.tg.notify('⚠️ <b>Website box office page:</b> this weekend\'s top 10 could not be confirmed, so the page still shows the last one.')


if __name__ == '__main__':
    sys.exit(main())
