#!/usr/bin/env python3
"""
Comparison cards for the Telegram channel, posted without approval at 19:00 Ghana time (UTC):
  Monday = box office, Wednesday = a director or star ranked, Friday = one film against another.

Safety rules (a topic that breaks one is dropped and the next one is tried):
  - every box office number must agree in TMDB and Wikipedia (within 5%), and the order must be the same in both
  - critics' scores come from Rotten Tomatoes through OMDb; if one film has none, viewer scores are used
  - viewer scores need enough votes, and films need to have been out for a while
  - no film on the takedown list, no topic repeated, no film shown again too soon
  - one card a day; if Telegram's answer is lost the card is never sent twice
  - switched off together with the news posts (tg_channel.json) or alone (compare.json {"enabled": false})
Usage: compare_poster.py [--dry-run] [--kind box|ranked|versus] [--topic year:2016] [--out DIR] [--seed N]
       Only a run without --dry-run posts, and only inside the timetable.
"""
import argparse, datetime, fcntl, html, io, json, math, os, random, re, time, unicodedata
import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
import tg_poster as tg

SWITCH = '/var/lib/trendimovies/compare.json'
FONTS = '/var/www/trendimovies/public/fonts/'
DAYS = {0: 'box', 2: 'ranked', 4: 'versus'}
HOUR_UTC = 19
W, H = 1080, 1350
CREAM, GOLD, RED, RED2, DARK, SOFT = '#f6e7c8', '#f2b632', '#7a1420', '#4d0b14', '#120508', '#cdbb98'
MARK = ['🔥', '❤️', '👍', '😱', '🤩']                       # all of them are free Telegram reactions
MEDAL = ['🥇', '🥈', '🥉', '4️⃣', '5️⃣']
SKIP_PEOPLE = {'woody allen', 'roman polanski', 'bryan singer', 'victor salva', 'harvey weinstein', 'kevin spacey', 'bill cosby', 'nate parker'}
SKIP_GENRES = {99, 10402, 10770}                          # documentary, music, TV movie
KEY = tg.read_env('/var/www/trendimovies/.env', 'TMDB_API_KEY')
OMDB = tg.read_env('/etc/trendimovies/compare.env', 'OMDB_API_KEY')
UA = {'User-Agent': 'CineCompare/1.0 (automated film card maker)'}
TODAY = datetime.datetime.now(datetime.timezone.utc).date()
http = requests.Session()


class Drop(Exception):
    """This topic is not good enough: try the next one."""


class Down(Drop):
    """The second source itself is not answering."""


def log(m):
    print(f"[compare {datetime.datetime.now().strftime('%H:%M:%S')}] {m}", flush=True)


# ------------------------------------------------------------ data
_cache = {}


def tmdb(path, **p):
    k = path + json.dumps(p, sort_keys=True)
    if k not in _cache:
        try:
            r = http.get('https://api.themoviedb.org/3' + path, params={**p, 'api_key': KEY}, timeout=20)
        except requests.RequestException as e:
            raise Drop(f'TMDB not reachable for {path}: {type(e).__name__}')      # never log the address: it holds the key
        if r.status_code != 200:
            raise Drop(f'TMDB answered {r.status_code} for {path}')
        _cache[k] = r.json()
    return _cache[k]


def wiki(host, **p):
    k = host + json.dumps(p, sort_keys=True)
    if k in _cache:
        return _cache[k]
    for wait in (1, 15, 40):                                 # one question at a time, slowly: Wikipedia blocks hasty robots
        time.sleep(wait)
        try:
            r = http.get(f'https://{host}/w/api.php', params={**p, 'format': 'json'}, headers=UA, timeout=30)
            if r.status_code == 200:
                _cache[k] = r.json()
                return _cache[k]
            why = r.status_code
            if why not in (429, 503):
                break
        except (requests.RequestException, ValueError) as e:
            why = type(e).__name__
    raise Down(f'{host} did not answer: {why}')


def text(h):
    h = re.sub(r'<(sup|style)\b.*?</\1>', '', h, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h))).strip()


def norm(t):
    t = unicodedata.normalize('NFKD', t.replace('&', ' and ')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]', '', t)


def movie(i):
    return tmdb(f'/movie/{i}', append_to_response='external_ids,images,credits', include_image_language='en,null')


def released(m):
    try:
        return datetime.date.fromisoformat(m.get('release_date') or '')
    except ValueError:
        return None


def out_for(m, days):
    d = released(m)
    return bool(d and (TODAY - d).days >= days)


def parse_gross(t):
    """'$1.545 billion' -> 1545000000. A wide range, or no dollar amount, gives None."""
    t = t.replace('\xa0', ' ')
    m = re.search(r'(?:US)?\$\s?([\d,.]+)(?:\s?[–-]\s?\$?([\d,.]+))?\s*(billion|million)?', t)
    if not m:
        return None
    mul = {'billion': 1e9, 'million': 1e6, None: 1}[m[3]]
    a = float(m[1].replace(',', '').rstrip('.')) * mul
    b = float(m[2].replace(',', '').rstrip('.')) * mul if m[2] else a
    return (a + b) / 2 if a > 0 and abs(a - b) <= 0.03 * a else None


def wiki_gross(m):
    q = (m.get('external_ids') or {}).get('wikidata_id')
    if not q:
        return None
    e = wiki('www.wikidata.org', action='wbgetentities', ids=q, props='sitelinks', sitefilter='enwiki')
    page = e.get('entities', {}).get(q, {}).get('sitelinks', {}).get('enwiki', {}).get('title')
    if not page:
        return None
    h = wiki('en.wikipedia.org', action='parse', page=page, prop='text', section=0, redirects=1).get('parse', {}).get('text', {}).get('*', '')
    c = re.search(r'>\s*Box office\s*</th>\s*<td[^>]*>(.*?)</td>', h, re.S)
    return parse_gross(text(c[1])) if c else None


def agree(a, b, tol=0.05):
    return bool(a and b and abs(a - b) <= tol * max(a, b))


def gross(m):
    a, b = m.get('revenue') or 0, wiki_gross(m)
    if not agree(a, b):
        raise Drop(f"box office of {m['title']} not confirmed (TMDB {a:,}, Wikipedia {b and int(b):,})" if b else f"no second source for the box office of {m['title']}")
    return b


def critics(m):
    """Rotten Tomatoes percentage through OMDb, or None."""
    i = (m.get('external_ids') or {}).get('imdb_id')
    if not OMDB or not i:
        return None
    k = 'omdb' + i
    if k not in _cache:
        try:
            d = http.get('https://www.omdbapi.com/', params={'apikey': OMDB, 'i': i}, timeout=20).json()
        except (requests.RequestException, ValueError):
            return None
        y = re.match(r'\d{4}', d.get('Year') or '')
        v = next((x['Value'] for x in d.get('Ratings', []) if x['Source'] == 'Rotten Tomatoes'), '')
        _cache[k] = int(v[:-1]) if re.fullmatch(r'\d{1,3}%', v) and y and abs(int(y[0]) - released(m).year) <= 1 else None
    return _cache[k]


def money(v):
    if v >= 1e9:
        return f'${v / 1e9:.2f}B'
    return f'${v / 1e6:.0f}M'


def year_table(y):
    """[(title, gross)] from the 'Highest-grossing films' table of the Wikipedia year page."""
    h = wiki('en.wikipedia.org', action='parse', page=f'{y} in film', prop='text', redirects=1).get('parse', {}).get('text', {}).get('*', '')
    for tb in re.findall(r'<table class="wikitable.*?</table>', h, re.S):
        if not re.search(r'highest[- ]grossing films of ' + str(y), text(tb)[:300], re.I) or 'gross' not in tb.lower():
            continue
        rows = []
        for tr in re.findall(r'<tr.*?</tr>', tb, re.S):
            t, g = re.search(r'<i>(.*?)</i>', tr, re.S), re.findall(r'\$[\d,]{9,}', text(tr))
            if t and g:
                rows.append((text(t[1]), parse_gross(g[-1])))
        return rows
    raise Drop(f'no box office table for {y}')


# ------------------------------------------------------------ topics
class Ctx:
    def __init__(self, conn, rnd):
        self.rnd, self.down = rnd, tg.taken_down()
        c = conn.cursor()
        c.execute("SELECT topic_key, kind, film_ids, created_at::date FROM tg_compare_posts WHERE status <> 'failed' ORDER BY created_at DESC")
        self.past = c.fetchall()
        c.execute("SELECT DISTINCT related_tmdb_id FROM news_items WHERE status='published' AND related_tmdb_id IS NOT NULL AND published_at > now() - interval '10 days'")
        self.news = {int(r[0]) for r in c.fetchall()}

    def used(self, key, days):
        return any(k == key and (TODAY - d).days < days for k, _, _, d in self.past)

    def recent_films(self, days):
        return {i for _, _, f, d in self.past if (TODAY - d).days < days for i in f}

    def hot(self):
        """Films people are talking about now; those in our own news come first."""
        seen, out = set(), []
        for path, p in (('/trending/movie/week', 1), ('/movie/now_playing', 1), ('/trending/movie/week', 2), ('/movie/popular', 1)):
            for m in tmdb(path, page=p, **({} if 'trending' in path else {'region': 'US'}))['results']:
                if m['id'] not in seen and not m.get('adult') and not SKIP_GENRES & set(m.get('genre_ids', [])):
                    seen.add(m['id'])
                    out.append(m)
        a = [m for m in out if m['id'] in self.news]
        b = [m for m in out if m['id'] not in self.news]
        self.rnd.shuffle(a)
        self.rnd.shuffle(b)
        return a + b

    def films_ok(self, ids, days, most):
        if set(ids) & self.down:
            raise Drop('a film is on the takedown list')
        if len(set(ids) & self.recent_films(days)) > most:
            raise Drop('these films were shown too recently')


def pic(m, kind='backdrops'):
    """Best picture address on TMDB: backdrops without words, posters in English."""
    lang = None if kind == 'backdrops' else 'en'
    c = [x for x in (m.get('images') or {}).get(kind, []) if x.get('iso_639_1') == lang and x['width'] >= 1000]
    if not c:
        raise Drop(f"no good picture for {m['title']}")
    c.sort(key=lambda x: (-x['vote_average'] * min(x['vote_count'], 10), -x['vote_count'], -x['width']))
    return c[0]['file_path']


def make_year(ctx, y):
    if ctx.used(f'year:{y}', 45 if y == TODAY.year else 700):
        raise Drop('used before')
    rows = year_table(y)[:6]
    if len(rows) < 6 or any(not a[1] or not b[1] or a[1] < b[1] for a, b in zip(rows, rows[1:])):
        raise Drop(f'the {y} table looks wrong')
    if rows[4][1] < 1e8:
        raise Drop(f'too early in {y}')
    found = tmdb('/discover/movie', primary_release_year=y, sort_by='revenue.desc')['results'][:10]
    byname = {norm(m['title']): m for m in found}
    films = []
    for t, g in rows[:5]:
        m = byname.get(norm(t))
        if not m:
            raise Drop(f'{t} ({y}) not matched on TMDB')
        m = movie(m['id'])
        if not agree(m['revenue'], g):
            raise Drop(f"{t}: TMDB {m['revenue']:,} and Wikipedia {int(g):,} disagree")
        films.append((m, g))
    rev = [m['revenue'] for m, _ in films]
    if rev != sorted(rev, reverse=True) or [norm(m['title']) for m in found[:5]] != [norm(m['title']) for m, _ in films]:
        raise Drop(f'the order for {y} differs between the sources')
    ctx.films_ok([m['id'] for m, _ in films], 14, 2)
    ago = TODAY.year - y
    now = y == TODAY.year
    head = '💰 <b>The biggest films of the year so far</b>' if now else f'💰 <b>These films ruled the box office in {y}</b>'
    lines = '\n'.join(f"{MEDAL[i]} {tg.esc(m['title'])} · <b>{money(g)}</b>" for i, (m, g) in enumerate(films))
    return dict(kind='box', key=f'year:{y}', ids=[m['id'] for m, _ in films], title=f'BIGGEST FILMS OF {y}',
                sub='Worldwide box office so far' if now else ('Worldwide box office' + (f', {ago} years ago' if ago > 1 else '')),
                rows=[(m['title'], '', money(g), pic(m)) for m, g in films], source='TMDB and Wikipedia',
                caption=f"{head}\n\n{lines}\n\n💬 <b>How many have you seen?</b>\n🔥 All 5\n👍 3 or 4\n😱 Fewer than 3")


def make_franchise(ctx, cid):
    if ctx.used(f'franchise:{cid}', 365):
        raise Drop('used before')
    c = tmdb(f'/collection/{cid}')
    parts = [movie(p['id']) for p in c['parts'] if released(p) and released(p) <= TODAY]
    if any(not out_for(m, 30) for m in parts):
        raise Drop(f"{c['name']}: the newest film is still opening")
    if not 3 <= len(parts) <= 12:
        raise Drop(f"{c['name']}: {len(parts)} films")
    rows = sorted(((m, gross(m)) for m in parts), key=lambda x: -x[1])
    if [m['id'] for m, _ in rows] != [m['id'] for m in sorted(parts, key=lambda m: -m['revenue'])]:
        raise Drop(f"{c['name']}: the order differs between the sources")
    name = re.sub(r'\s*\(?(Collection|Trilogy|Franchise|Saga)\)?$', '', c['name']).strip()
    n = len(rows)
    rows = rows[:5]
    ctx.films_ok([m['id'] for m, _ in rows], 14, 1)
    lines = '\n'.join(f"{MARK[i]} {tg.esc(m['title'])} ({released(m).year}) · <b>{money(g)}</b>" for i, (m, g) in enumerate(rows))
    return dict(kind='box', key=f'franchise:{cid}', ids=[m['id'] for m, _ in rows], title=f'{name.upper()}: WHO EARNED MOST?',
                sub=f'Worldwide box office, {"top 5 of " + str(n) if n > 5 else "all " + str(n)} films',
                rows=[(m['title'], str(released(m).year), money(g), pic(m)) for m, g in rows], source='TMDB and Wikipedia',
                caption=f"💰 <b>{tg.esc(name)}: which film earned the most?</b>\n\n{lines}\n\n💬 <b>The money has spoken. Which one is YOUR favourite?</b>\nTap its emoji 👇")


def make_person(ctx, role, pid, name):
    if ctx.used(f'{role}:{pid}', 365) or name.lower() in SKIP_PEOPLE:
        raise Drop('used before or skipped')
    cr = tmdb(f'/person/{pid}/movie_credits')
    if role == 'director':
        c = [m for m in cr['crew'] if m.get('job') == 'Director']
        need = 400
    else:
        c = [m for m in cr['cast'] if m.get('order', 99) <= 1 and not re.search(r'voice|self|uncredited', m.get('character') or '', re.I)]
        need = 2000
    c = {m['id']: m for m in c if m['vote_count'] >= need and out_for(m, 21) and not m.get('adult') and not SKIP_GENRES & set(m['genre_ids'])}
    films = [m for m in (movie(i) for i in c) if (m.get('runtime') or 0) >= 60]
    if len(films) < (5 if role == 'director' else 8):
        raise Drop(f'{name}: only {len(films)} films with enough votes')
    what = 'films' if role == 'director' else 'lead roles'
    pct = {m['id']: critics(m) for m in films} if role == 'director' and len(films) <= 20 else {}
    if pct and all(v is not None for v in pct.values()):      # every film needs a score, or the ranking would be wrong
        val, show = (lambda m: pct[m['id']]), (lambda m: f"{pct[m['id']]}%")
        sub, src, who = f"Top 5 {what}, by critics' score", 'Rotten Tomatoes', 'critics'
    else:
        val, show = (lambda m: m['vote_average']), (lambda m: f"{m['vote_average']:.1f}")
        sub, src, who = f'Top 5 {what}, by viewer score out of 10', 'TMDB viewer scores', 'viewers'
    films.sort(key=lambda m: (-val(m), -m['vote_count']))
    top = films[:5]
    if val(top[4]) < (60 if who == 'critics' else 6.5) or sum(m['vote_count'] for m in top) < 15000:
        raise Drop(f'{name}: not well known or not well liked enough for a top 5')
    if len({show(m) for m in top}) < 3:
        raise Drop(f'{name}: the scores are nearly all the same')
    ctx.films_ok([m['id'] for m in top], 14, 1)
    lines = '\n'.join(f"{MARK[i]} {tg.esc(m['title'])} · <b>{show(m)}</b>" for i, m in enumerate(top))
    return dict(kind='ranked', key=f'{role}:{pid}', ids=[m['id'] for m in top], title=f'{name.upper()}, RANKED', sub=sub,
                rows=[(m['title'], str(released(m).year), show(m), pic(m)) for m in top], source=src,
                caption=f"🎬 <b>{tg.esc(name)}: the top 5 {what}, picked by {who}</b>\n\n{lines}\n\n💬 <b>Did they get it right? Which one is number 1 for you?</b>\nTap its emoji 👇")


def make_versus(ctx, a, b):
    a, b = movie(a), movie(b)
    if ctx.used('vs:%d-%d' % tuple(sorted((a['id'], b['id']))), 3650):
        raise Drop('used before')
    ctx.films_ok([a['id'], b['id']], 21, 0)
    stats = [('VIEWER SCORE', f"{a['vote_average']:.1f}", f"{b['vote_average']:.1f}", round(a['vote_average'], 1), round(b['vote_average'], 1))]
    src = ['TMDB']
    ca, cb = critics(a), critics(b)
    if ca is not None and cb is not None:
        stats.append(('CRITICS', f'{ca}%', f'{cb}%', ca, cb))
        src.append('Rotten Tomatoes')
    try:
        ga, gb = gross(a), gross(b)
        stats.append(('BOX OFFICE', money(ga), money(gb), ga if money(ga) != money(gb) else gb, gb))
        src.append('Wikipedia')
    except Drop as e:
        log(f'versus without box office: {e}')
    if not (a.get('runtime') and b.get('runtime')):
        raise Drop('no running time')
    stats.append(('LENGTH', *(f"{m['runtime'] // 60}h {m['runtime'] % 60:02d}m" for m in (a, b)), 0, 0))
    icon = {'VIEWER SCORE': '⭐', 'CRITICS': '🍅', 'BOX OFFICE': '💰', 'LENGTH': '⏱'}
    ln = '\n'.join(f'{icon[x[0]]} {x[0].capitalize()}: <b>{x[1]}</b> vs <b>{x[2]}</b>' for x in stats)
    return dict(kind='versus', key='vs:%d-%d' % tuple(sorted((a['id'], b['id']))), ids=[a['id'], b['id']], title='WHICH ONE WINS?',
                sub='Two films. One vote. You decide.', films=[(m['title'], str(released(m).year), pic(m, 'posters')) for m in (a, b)], stats=stats, source=', '.join(src),
                caption=f"⚔️ <b>{tg.esc(a['title'])} or {tg.esc(b['title'])}?</b>\n\n{ln}\n\n💬 <b>You can only keep one. Vote now:</b>\n🔥 {tg.esc(a['title'])}\n❤️ {tg.esc(b['title'])}")


def topics(ctx, kind):
    """Yields functions that build a topic, best idea first."""
    if kind == 'box':
        fr = []
        for m in ctx.hot()[:30]:
            c = (movie(m['id']).get('belongs_to_collection') or {}).get('id')
            if c and c not in fr:
                fr.append(c)
        years = [TODAY.year - n for n in (10, 20, 30, 15, 25, 5)]
        ctx.rnd.shuffle(years)
        years += [y for y in range(TODAY.year - 1, 1994, -1) if y not in years]
        last = next((k for k, kd, _, _ in ctx.past if kd == 'box'), '')
        F = [lambda c=c: make_franchise(ctx, c) for c in fr[:12]]
        Y = [lambda y=y: make_year(ctx, y) for y in years[:14]]
        now = [lambda: make_year(ctx, TODAY.year)]
        yield from (now + F + Y if last.startswith('year') else now + Y + F)
    elif kind == 'ranked':
        D, S = [], []
        for m in ctx.hot()[:30]:
            cr = movie(m['id'])['credits']
            d = [x for x in cr['crew'] if x.get('job') == 'Director']
            if len(d) == 1:
                D.append((d[0]['id'], d[0]['name']))
            S += [(x['id'], x['name']) for x in cr['cast'][:2]]
        last = next((k for k, kd, _, _ in ctx.past if kd == 'ranked'), '')
        D = [lambda p=p: make_person(ctx, 'director', *p) for p in dict.fromkeys(D)]
        S = [lambda p=p: make_person(ctx, 'star', *p) for p in dict.fromkeys(S)]
        yield from (S + D if last.startswith('director') else D + S)
    else:
        for m in ctx.hot()[:40]:
            if m['vote_count'] < 2000 or not out_for(m, 14) or m['original_language'] != 'en':
                continue
            col = (movie(m['id']).get('belongs_to_collection') or {}).get('id')
            n = 0
            for o in tmdb(f"/movie/{m['id']}/recommendations")['results']:
                if n < 3 and o['vote_count'] >= 4000 and out_for(o, 14) and not o.get('adult') \
                        and o['original_language'] == 'en' and len(set(o['genre_ids']) & set(m['genre_ids'])) >= 2 \
                        and (not col or (movie(o['id']).get('belongs_to_collection') or {}).get('id') != col):
                    yield lambda a=m['id'], b=o['id']: make_versus(ctx, a, b)
                    n += 1


# ------------------------------------------------------------ drawing
def font(size, bold=True):
    return ImageFont.truetype(FONTS + ('Roboto-Bold.ttf' if bold else 'Roboto-Regular.ttf'), size)


def tall(txt, size, color, maxw, squeeze=0.78):
    """Poster-style narrow letters: bold text squeezed sideways, made smaller until it fits."""
    while True:
        f = font(size)
        x0, y0, x1, y1 = f.getbbox(txt)
        w = int((x1 - x0) * squeeze)
        if w <= maxw or size <= 24:
            break
        size -= 2
    im = Image.new('RGBA', (x1 - x0 + 4, y1 - y0 + 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((2 - x0, 2 - y0), txt, font=f, fill=color)
    return im.resize((max(1, int(im.width * squeeze)), im.height), Image.LANCZOS)


def wrap(txt, f, maxw, most):
    lines = []
    for w in txt.split():
        if lines and f.getlength(lines[-1] + ' ' + w) <= maxw:
            lines[-1] += ' ' + w
        else:
            lines.append(w)
    return lines if len(lines) <= most and all(f.getlength(x) <= maxw for x in lines) else None


def fit(txt, size, maxw, most, least=24):
    while size >= least:
        f = font(size)
        lines = wrap(txt, f, maxw, most)
        if lines:
            return f, lines
        size -= 2
    raise Drop(f'title does not fit: {txt}')


def photo(path, size='w1280'):
    try:
        r = http.get(f'https://image.tmdb.org/t/p/{size}{path}', timeout=30)
        r.raise_for_status()
        im = Image.open(io.BytesIO(r.content)).convert('RGB')
    except Exception as e:
        raise Drop(f'picture did not load: {type(e).__name__}')
    if sum(ImageOps.grayscale(im).resize((1, 1)).tobytes()) < 6:
        raise Drop('picture is almost black')
    return im


def shade(w, h, a, b):
    """Dark layer going from strength a (left) to b (right)."""
    m = Image.new('L', (256, 1))
    m.putdata([int(a + (b - a) * i / 255) for i in range(256)])
    return m.resize((w, h))


def frame(t):
    im = Image.new('RGB', (W, H), DARK)
    im.paste(Image.composite(Image.new('RGB', (W, 200), RED2), Image.new('RGB', (W, 200), RED), shade(W, 200, 0, 255)), (0, 0))
    d = ImageDraw.Draw(im)
    x = tall(t['title'], 88, CREAM, W - 112)
    im.paste(x, (56, 38 + (76 - x.height) // 2), x)
    d.text((56, 132), t['sub'], font=font(34), fill=GOLD)
    d.rectangle((0, 200, W, 205), fill=GOLD)
    d.rectangle((0, 1240, W, 1245), fill=GOLD)
    s = 4                                                    # logo drawn large, then made small: clean edges
    lg = Image.new('RGBA', (64 * s, 64 * s), (0, 0, 0, 0))
    l = ImageDraw.Draw(lg)
    l.arc((2 * s, 2 * s, 62 * s, 62 * s), 45, 315, fill=CREAM, width=11 * s)
    l.polygon([(33.5 * s + (5.5 if i % 2 else 14) * s * math.cos(math.radians(-90 + 36 * i)), 32 * s + (5.5 if i % 2 else 14) * s * math.sin(math.radians(-90 + 36 * i))) for i in range(10)], fill=GOLD)
    lg = lg.resize((64, 64), Image.LANCZOS)
    im.paste(lg, (56, 1266), lg)
    d.text((138, 1262), 'Cine Republic', font=font(32), fill=CREAM)
    d.text((138, 1300), 'Telegram: @cinerepublic', font=font(29), fill=GOLD)
    d.text((W - 56, 1267), f"{t['source']}, {TODAY.day} {TODAY:%b %Y}", font=font(23, False), fill=SOFT, anchor='ra')
    d.text((W - 56, 1302), 'Images: TMDB', font=font(23, False), fill=SOFT, anchor='ra')
    return im, d


def draw_rows(t):
    im, d = frame(t)
    n = len(t['rows'])
    top, rh = 205, (1240 - 205) / n
    pw = 560
    for i, (name, small, val, p) in enumerate(t['rows']):
        y0, y1 = int(top + i * rh) + (5 if i else 0), int(top + (i + 1) * rh)
        h = y1 - y0
        ph = ImageOps.fit(photo(p), (pw, h), Image.LANCZOS, centering=(0.5, 0.22))
        fade = shade(260, h, 0, 255)
        ph.paste(Image.new('RGB', (260, h), DARK), (pw - 260, 0), fade)
        im.paste(ph, (0, y0))
        if i:
            d.rectangle((0, y0 - 5, W, y0 - 1), fill=GOLD)
        col = GOLD if i == 0 else CREAM
        v = tall(val, 104 if n > 3 else 128, col, 300)
        im.paste(v, (W - 56 - v.width, y0 + (h - v.height) // 2), v)
        room = W - 56 - 300 + (300 - v.width) - 24 - 490
        f, lines = fit(name, 40, room, 3)
        lh = f.size * 1.14
        hh = lh * len(lines) + (34 if small else 0)
        y = y0 + (h - hh) / 2
        for ln in lines:
            d.text((490, y), ln, font=f, fill=CREAM, stroke_width=3, stroke_fill=DARK)
            y += lh
        if small:
            d.text((490, y + 3), small, font=font(27, False), fill=GOLD, stroke_width=2, stroke_fill=DARK)
        b = (24, y0 + 18, 80, y0 + 74)
        d.ellipse(b, fill=GOLD if i == 0 else DARK, outline=GOLD, width=3)
        d.text((52, y0 + 46), str(i + 1), font=font(32), fill=DARK if i == 0 else GOLD, anchor='mm')
    return im


def draw_versus(t):
    im, d = frame(t)
    n = len(t['stats'])
    sh = 304 // n if n > 3 else 76
    bottom = 1240 - n * sh
    name_h = 96
    ph_h = bottom - 205 - name_h
    for i, (name, year, p) in enumerate(t['films']):
        x = i * 540
        po = photo(p, 'w780')                                # the whole poster, on a dark blurred copy of itself
        bg = ImageOps.fit(po, (540, ph_h)).filter(ImageFilter.GaussianBlur(28))
        im.paste(Image.blend(bg, Image.new('RGB', bg.size, DARK), 0.55), (x, 205))
        po = ImageOps.contain(po, (500, ph_h - 36), Image.LANCZOS)
        im.paste(po, (x + (540 - po.width) // 2, 205 + (ph_h - po.height) // 2))
        f, lines = fit(f'{name} ({year})', 34, 480, 2, 20)
        y = 205 + ph_h + (name_h - f.size * 1.15 * len(lines)) / 2
        for ln in lines:
            d.text((x + 270, y), ln, font=f, fill=CREAM, anchor='ma')
            y += f.size * 1.15
    d.rectangle((537, 205, 542, 205 + ph_h), fill=GOLD)
    cy = 205 + ph_h // 2
    d.ellipse((470, cy - 70, 610, cy + 70), fill=RED, outline=GOLD, width=7)
    v = tall('VS', 74, CREAM, 100, 0.9)
    im.paste(v, (540 - v.width // 2, cy - v.height // 2), v)
    for k, (label, a, b, na, nb) in enumerate(t['stats']):
        y = bottom + k * sh
        d.rectangle((0, y, W, y + 2), fill=RED)
        d.text((540, y + sh // 2), label, font=font(25), fill=SOFT, anchor='mm')
        for x, s, win in ((215, a, na > nb), (865, b, nb > na)):
            z = tall(s, 52, GOLD if win else CREAM, 260)
            im.paste(z, (x - z.width // 2, y + (sh - z.height) // 2 + 1), z)
    return im


def build(ctx, kind, only=None):
    if only:
        k, v = only.split(':')
        jobs = [{'year': lambda: make_year(ctx, int(v)), 'franchise': lambda: make_franchise(ctx, int(v)), 'vs': lambda: make_versus(ctx, *map(int, v.split('-'))),
                 'director': lambda: make_person(ctx, k, int(v), tmdb(f'/person/{v}')['name']), 'star': lambda: make_person(ctx, k, int(v), tmdb(f'/person/{v}')['name'])}[k]]
    else:
        jobs = topics(ctx, kind)
    down = 0
    for job in jobs:
        try:
            t = job()
            im = (draw_versus if t['kind'] == 'versus' else draw_rows)(t)
            t['caption'] += f"\n\n📰 {t['source']}\n🖼 <i>Images: TMDB</i>\n🎬 @cinerepublic"
            if len(re.sub('<[^>]+>', '', t['caption'])) > 1000:
                raise Drop('caption too long')
            b = io.BytesIO()
            im.save(b, 'JPEG', quality=93)
            t['jpg'] = b.getvalue()
            return t
        except Down as e:
            log(f'dropped: {e}')
            down += 1
            if down >= 3:
                log('the second source is down, stopping')
                return None
        except Drop as e:
            log(f'dropped: {e}')
        except (KeyError, TypeError, ValueError, IndexError) as e:
            log(f'dropped, unexpected data: {type(e).__name__} {e}')
    return None


# ------------------------------------------------------------ posting
def send(token, chat, t):
    """('sent', id) / ('failed', why) / ('unknown', why). Unknown is never tried again."""
    try:
        r = requests.post(f'https://api.telegram.org/bot{token}/sendPhoto', data={'chat_id': chat, 'caption': t['caption'], 'parse_mode': 'HTML'},
                          files={'photo': ('card.jpg', t['jpg'], 'image/jpeg')}, timeout=60)
        d = r.json()
    except (requests.RequestException, ValueError) as e:
        return 'unknown', type(e).__name__                    # never keep the text: it holds the token
    if d.get('ok'):
        return 'sent', d['result']['message_id']
    return ('unknown' if r.status_code >= 500 else 'failed'), f"{d.get('error_code')} {d.get('description')}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--kind', choices=['box', 'ranked', 'versus'])
    ap.add_argument('--topic')
    ap.add_argument('--out', default='.')
    ap.add_argument('--seed', type=int)
    a = ap.parse_args()
    if not a.dry_run and (a.kind or a.topic or a.seed is not None):
        ap.error('--kind, --topic and --seed are for --dry-run only')
    now = datetime.datetime.now(datetime.timezone.utc)
    kind = a.kind or DAYS.get(now.weekday())
    if not a.dry_run:
        if not kind or now.hour != HOUR_UTC:
            return                                            # cron also calls at the other summer/winter hour
        try:
            sw, conf = json.load(open(SWITCH)), json.load(open(tg.CONF))
        except Exception:
            return log('not configured')
        if not sw.get('enabled') or not conf.get('enabled'):
            return log('switched off')
        token, chat = tg.read_env(tg.ENVF, 'TG_NEWS_BOT_TOKEN'), conf.get('chat')
        if not token or chat != sw.get('chat'):
            return log('no token, or the channel was changed: set it in compare.json too')
        lock = open('/tmp/tg_compare.lock', 'w')
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
    conn = tg.db()
    cur = conn.cursor()
    if not a.dry_run:
        cur.execute("SELECT count(*) FROM tg_compare_posts WHERE status <> 'failed' AND created_at > now() - interval '20 hours'")
        if cur.fetchone()[0]:
            return log('already posted today')
    ctx = Ctx(conn, random.Random(a.seed if a.seed is not None else TODAY.toordinal()))
    conn.commit()
    t = build(ctx, kind or 'box', a.topic)
    if not t:
        log('no topic passed the checks')
        if not a.dry_run and now.minute >= 30:
            tg.notify('🎬 <b>Cine Republic:</b> no comparison card today. No topic passed the number checks.')
        return
    if a.dry_run:
        p = os.path.join(a.out, f"{t['kind']}-{t['key'].replace(':', '_')}.jpg")
        open(p, 'wb').write(t['jpg'])
        log(f"WOULD POST {t['key']} -> {p}")
        print(t['caption'])
        return
    cur.execute("INSERT INTO tg_compare_posts (kind, topic_key, film_ids, status) VALUES (%s,%s,%s,'sending') RETURNING id", (t['kind'], t['key'], t['ids']))
    rid = cur.fetchone()[0]
    conn.commit()
    st, res = send(token, chat, t)
    cur.execute('UPDATE tg_compare_posts SET status=%s, message_id=%s, error=%s WHERE id=%s', (st, res if st == 'sent' else None, None if st == 'sent' else str(res)[:300], rid))
    conn.commit()
    log(f"{st} {t['key']}: {res}")
    if st == 'sent':
        tg.notify(f"🎬 <b>Comparison card posted</b>\n{html.escape(t['title'])}\nhttps://t.me/{chat.lstrip('@')}/{res}")
    else:
        tg.notify(f"⚠️ <b>Comparison card {st}</b>\n{html.escape(t['title'])}: {html.escape(str(res))}\nPlease look at the channel.")


if __name__ == '__main__':
    main()
