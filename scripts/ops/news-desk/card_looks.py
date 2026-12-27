"""The looks of the Cine Republic cards, as HTML. card_shot.py turns the HTML into a picture."""
import html, os, random, shutil, subprocess, tempfile, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
e = html.escape
BARS = ['#ff3b4e,#ffb02e', '#ff7a18,#ffd34d', '#1fb6ff,#7af0ff', '#a64bff,#ff6ad5', '#19c37d,#b6ff6a']
GLOW = ['#ffcf3f', '#22d3ff', '#ff5fd2', '#8dffb0', '#ffb27a']
SKIES = [('#ff2d78', '#ff8a00', '#1b4dff', '#3a0a6b'), ('#00b3ff', '#ff3d9a', '#5b1bff', '#0b1c5e'), ('#ff5a1f', '#ffc21f', '#b4005a', '#4a0632'), ('#00c9a7', '#2f6bff', '#8a1bff', '#0a2a4f')]
LOGO = '<svg width="60" height="60" viewBox="0 0 64 64"><path d="M52 53A29 29 0 1 1 52 11" fill="none" stroke="#fff3d6" stroke-width="10"/><path d="M33 18l4.200 9.200 10 1-7.500 6.700 2.200 9.800-8.900-5.100-8.900 5.100 2.200-9.800-7.500-6.700 10-1z" fill="#ffc53d"/></svg>'
CSS = '''@font-face{font-family:Anton;src:url(Anton-Regular.ttf)}@font-face{font-family:Outfit;src:url(Outfit.ttf);font-weight:100 900}
*{box-sizing:border-box;margin:0}body{width:1080px;height:1350px;position:relative;overflow:hidden;background:#07060d;color:#fff;font-family:Outfit,'DejaVu Sans'}
.gold{background:linear-gradient(180deg,#fff6d8 8%,#ffd25e 45%,#ff9d2e 78%,#ffe9a8);-webkit-background-clip:text;color:transparent;filter:drop-shadow(0 5px 14px #000c)}
.a{font-family:Anton;font-weight:400;text-transform:uppercase;white-space:nowrap}.num{font-family:Anton;line-height:1.15;white-space:nowrap}
.ft{position:absolute;left:52px;right:52px;bottom:30px;display:flex;align-items:center;gap:18px;font-size:27px;line-height:1.2;z-index:9}.ft b{display:block;font-size:31px}.ft i{font-style:normal;color:#ffc53d;font-weight:600}.ft p{margin-left:auto;text-align:right;font-size:21px;color:#ffffffb8;line-height:1.4}'''


def img(path, size):
    return f'https://image.tmdb.org/t/p/{size}{path}'


def foot(t):
    return f'<div class=ft>{LOGO}<div><b>Cine Republic</b><i>Telegram: @cinerepublic</i></div><p>{e(t["source"])}<br>{e(t["day"])} · Images: TMDB</p></div>'


def premiere(t):
    n = len(t['rows'])
    h, gap = {3: (170, 18), 4: (128, 14), 5: (102, 11)}[n]
    top = max(t['nums'])
    rows = ''.join(f'''<div class=r><img src="{img(po, 'w342')}"><div class=m><div class=t data-fit="{int(h * .56)}"><span>{i + 1}</span>{e(name)}<em>{e(small)}</em></div>
<div class=bar><u style="width:{max(6, 100 * v / (t.get('full') or top)):.1f}%;background:linear-gradient(90deg,{BARS[i]})"></u></div></div><div class=num>{e(val)}</div></div>'''
                   for i, ((name, small, val, _), po, v) in enumerate(zip(t['rows'], t['posters'], t['nums'])))
    return f'''<style>{CSS}.bg{{position:absolute;left:0;top:0;width:1080px;height:850px;object-fit:cover;object-position:50% 25%;filter:saturate(1.3) contrast(1.08)}}
.gr{{position:absolute;inset:0;background:radial-gradient(700px 480px at 90% 3%,#ff7a1888,transparent 70%),radial-gradient(700px 600px at 0 35%,#0a84ff55,transparent 70%),linear-gradient(180deg,#07060d44 0,#07060d00 16%,#07060d99 41%,#07060df2 56%,#07060d 63%)}}
.hd{{position:absolute;left:52px;width:976px;bottom:726px}}.k{{font-weight:800;letter-spacing:6px;color:#ffc53d;font-size:27px;margin-bottom:4px;white-space:nowrap;text-shadow:0 2px 10px #000}}.hd .a{{font-size:118px;line-height:1.12}}
.rs{{position:absolute;left:44px;right:44px;top:648px;display:grid;gap:{gap}px}}.r{{display:flex;align-items:center;gap:26px;height:{h}px;padding:0 30px 0 14px;border-radius:22px;background:linear-gradient(100deg,#ffffff26,#ffffff0d);border:1px solid #ffffff30;box-shadow:0 10px 30px #0008}}
.r img{{height:{h - 20}px;aspect-ratio:2/3;object-fit:cover;border-radius:9px;box-shadow:0 4px 14px #000a}}.m{{flex:1;min-width:0}}.t{{font-weight:800;font-size:36px;line-height:1.15}}.t span{{color:#ffc53d;margin-right:16px}}.t em{{font-style:normal;font-weight:400;font-size:.7em;color:#ffffffa8;margin-left:14px}}
.bar{{height:12px;border-radius:9px;background:#ffffff1f;margin-top:10px}}.bar u{{display:block;height:100%;border-radius:9px;box-shadow:0 0 18px #ffffff40}}.r .num{{font-size:56px}}</style>
<img class=bg src="{img(t['rows'][0][3], 'original')}"><div class=gr></div><div class=hd><div class=k data-fit>{e(t['kick'].upper())}</div><div class="a gold" data-fit>{e(t['h1'][0])}</div><div class="a gold" data-fit>{e(t['h1'][1])}</div></div><div class=rs>{rows}</div>{foot(t)}'''


def top10(t):
    """Ten rows; the coloured part of each row shows its share of the first film's money."""
    rows = ''.join(f'''<div class="r{' one' if i == 0 else ''}"><u style="width:{max(1, 100 * v / t['nums'][0]):.1f}%;background:linear-gradient(90deg,{BARS[i % 5]})"></u><div class="num n">{i + 1}</div>{f'<img src="{img(po, "w185")}">' if po else '<s></s>'}
<div class=t data-fit=78>{e(name)}</div><div class="num v">{e(val)}</div></div>''' for i, ((name, small, val, _), po, v) in enumerate(zip(t['rows'], t['posters'], t['nums'])))
    return f'''<style>{CSS}.bg{{position:absolute;left:0;top:0;width:1080px;height:608px;object-fit:cover;object-position:50% 25%;filter:saturate(1.3) contrast(1.08)}}
.gr{{position:absolute;inset:0;background:radial-gradient(700px 480px at 90% 3%,#ff7a1866,transparent 70%),radial-gradient(900px 700px at 0 70%,#0a84ff3d,transparent 70%),radial-gradient(800px 600px at 100% 100%,#a64bff33,transparent 70%),linear-gradient(180deg,#07060d33 0,#07060d00 12%,#07060d99 27%,#07060df2 38%,#07060d 45%)}}
.hd{{position:absolute;left:52px;width:976px;bottom:954px}}.k{{font-weight:800;letter-spacing:6px;color:#ffc53d;font-size:27px;white-space:nowrap;text-shadow:0 2px 10px #000}}.hd .a{{font-size:138px;line-height:1.14}}
.rs{{position:absolute;left:40px;right:40px;top:410px;display:grid;gap:7px}}.r{{position:relative;overflow:hidden;display:flex;align-items:center;gap:18px;height:74px;padding:0 26px 0 14px;border-radius:16px;background:#ffffff17;border:1px solid #ffffff2b}}.r.one{{height:92px;border:2px solid #ffc53d}}
.r u{{position:absolute;left:0;top:0;bottom:0;opacity:.42}}.r>*:not(u){{position:relative}}.n{{width:46px;text-align:center;font-size:36px;color:#ffc53d}}.r img,.r s{{height:64px;width:43px;object-fit:cover;border-radius:6px;box-shadow:0 3px 10px #000a;background:#ffffff22}}.one img{{height:80px;width:54px}}
.t{{flex:1;min-width:0;font-weight:800;font-size:33px;line-height:1.1;text-shadow:0 2px 8px #000b}}.one .t{{font-size:40px}}.v{{font-size:44px;text-shadow:0 2px 8px #000b}}.one .v{{font-size:58px;color:#ffd25e}}</style>
<img class=bg src="{img(t['rows'][0][3], 'original')}"><div class=gr></div><div class=hd><div class=k data-fit>{e(t['kick'].upper())}</div><div class="a gold" data-fit>{e(t['h1'][0])}</div></div><div class=rs>{rows}</div>{foot(t)}'''


def sky(t):
    a, b, c, d = SKIES[zlib.crc32(t['key'].encode()) % len(SKIES)]
    return f'''body{{background:radial-gradient(900px 700px at 12% 0,{a},transparent 66%),radial-gradient(900px 800px at 100% 18%,{b},transparent 62%),radial-gradient(1000px 900px at 50% 100%,{c},transparent 66%),{d}}}
.ray{{position:absolute;inset:-400px;background:repeating-conic-gradient(from 0deg at 50% 50%,#ffffff13 0 6deg,transparent 6deg 14deg)}}
.h{{position:absolute;left:46px;width:988px;top:36px;text-align:center;font-size:100px;line-height:1.2;text-shadow:0 7px 0 #0005,0 12px 30px #0008}}.s{{position:absolute;top:150px;left:46px;width:988px;text-align:center;font-size:32px;font-weight:600;white-space:nowrap;text-shadow:0 3px 12px #000a}}
.f{{position:absolute;inset:1226px 0 0;background:#0b0420e0}}'''


def podium(t):
    n = len(t['rows'])
    big, sm = {3: (450, 312), 4: (372, 316), 5: (330, 300)}[n]
    cx = (1080 - big) // 2
    pos = [(1, cx - sm + 8 if n == 3 else 40, 346, sm), (0, cx, 252, big), (2, cx + big - 8 if n == 3 else 1040 - sm, 346, sm)]
    if n == 3:
        pos = [(1, 28, 372, sm), (0, cx, 252, big), (2, 1052 - sm, 372, sm)]
    P = ''.join(f'''<div class=p style="--g:{GLOW[k]};left:{x}px;top:{y}px;width:{w}px;z-index:{3 - k}"><div class=d>{k + 1}</div><img src="{img(t['posters'][k], 'w780')}"><div class=num style="font-size:{78 if k == 0 else 62}px">{e(t['rows'][k][2])}</div><b data-fit=72>{e(t['rows'][k][0])}</b></div>''' for k, x, y, w in pos)
    rh = 128 if n == 4 else 98
    X = ''.join(f'''<div class=x style="top:{1212 - (n - i) * (rh + 12)}px;height:{rh}px;--g:{GLOW[i]}"><div class=num>{i + 1}</div><img src="{img(t['posters'][i], 'w342')}"><b data-fit="{rh - 20}">{e(t['rows'][i][0])}</b><div class="num v">{e(t['rows'][i][2])}</div></div>''' for i in range(3, n))
    return f'''<style>{CSS}{sky(t)}.p{{position:absolute;text-align:center}}.p img{{width:100%;aspect-ratio:2/3;object-fit:cover;border-radius:20px;border:6px solid var(--g);box-shadow:0 0 46px var(--g),0 24px 50px #0009;display:block}}.p .num{{margin-top:12px;color:var(--g);text-shadow:0 5px 18px #000c}}.p b{{font-size:28px;line-height:1.2;display:block;text-shadow:0 3px 12px #000c}}
.d{{position:absolute;left:50%;top:-34px;transform:translateX(-50%);width:76px;height:76px;border-radius:50%;background:var(--g);color:#1a0630;font:400 42px/76px Anton;box-shadow:0 6px 20px #0008}}
.x{{position:absolute;left:44px;right:44px;border-radius:24px;background:#12042fc4;border:2px solid #ffffff40;display:flex;align-items:center;gap:26px;padding:0 32px 0 24px}}.x img{{height:calc(100% - 18px);aspect-ratio:2/3;object-fit:cover;border-radius:9px}}.x b{{font-size:34px;line-height:1.15;flex:1;min-width:0}}.x .num{{color:var(--g);font-size:56px}}</style>
<div class=ray></div><div class="a h" data-fit>{e(t['title'])}</div><div class=s data-fit>{e(t['sub'])}</div>{P}{X}<div class=f></div>{foot(t)}'''


def versus(t):
    n = len(t['stats'])
    F = ''.join(f'<div class=p style="--g:{GLOW[1 + i]};left:{72 + 536 * i}px;transform:rotate({-2.5 + 5 * i}deg)"><img src="{img(p, "w780")}"></div><div class=n style="left:{40 + 520 * i}px" data-fit=76>{e(name)} <em>{year}</em></div>' for i, (name, year, p) in enumerate(t['films']))
    S = ''.join(f'<div class=st><div class="num{" w" if na > nb else ""}">{e(a)}</div><span>{e(label)}</span><div class="num{" w" if nb > na else ""}">{e(b)}</div></div>' for label, a, b, na, nb in t['stats'])
    rh = min(76, 268 // n)
    return f'''<style>{CSS}{sky(t)}.p{{position:absolute;top:226px;width:400px}}.p img{{width:100%;aspect-ratio:2/3;object-fit:cover;border-radius:22px;border:6px solid var(--g);box-shadow:0 0 54px var(--g),0 26px 54px #000a;display:block}}
.vs{{position:absolute;left:450px;top:436px;width:180px;height:180px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#ffe89a,#ffb02e 55%,#ff5a1f);border:8px solid #fff;color:#3a0520;font:400 88px/160px Anton;text-align:center;box-shadow:0 0 70px #ffb02e,0 16px 40px #000a;z-index:5}}
.n{{position:absolute;top:852px;width:480px;text-align:center;font-weight:800;font-size:33px;line-height:1.15;text-shadow:0 3px 12px #000c}}.n em{{font-style:normal;font-weight:400;opacity:.8}}
.b{{position:absolute;left:44px;right:44px;top:940px;border-radius:26px;background:#12042fc9;border:2px solid #ffffff40}}.st{{display:flex;align-items:center;height:{rh}px;border-top:1px solid #ffffff26}}.st:first-child{{border:0}}.st .num{{flex:1;text-align:center;font-size:{int(rh * .62)}px}}.st .w{{color:#ffcf3f;text-shadow:0 0 22px #ffcf3f99}}.st span{{width:230px;text-align:center;font-weight:600;letter-spacing:3px;font-size:22px;color:#ffffffc4}}</style>
<div class=ray></div><div class="a h" data-fit>{e(t['title'])}</div><div class=s data-fit>{e(t['sub'])}</div>{F}<div class=vs>VS</div><div class=b>{S}</div><div class=f></div>{foot(t)}'''


def birthday(t):
    r = random.Random(t['key'])
    a, b, c = r.choice([('#5a0f4f', '#c2371f', '#1b0a2e'), ('#0b2f6b', '#a01f7a', '#130a2e'), ('#0a4a52', '#1f5fc2', '#0a1030'), ('#6b1030', '#d9661f', '#210a24')])
    bok = ''
    for _ in range(46):
        s = r.randint(24, 150)
        bok += f'<i style="left:{r.randint(-60, 1040)}px;top:{r.randint(-60, 820)}px;width:{s}px;height:{s}px;background:{r.choice(["#ffc53d", "#ff7a18", "#ff4d8d", "#ffe9a8"])};opacity:{r.uniform(.12, .4):.2f};filter:blur({r.randint(1, 9)}px)"></i>'
    k = len(t['posters'])
    return f'''<style>{CSS}body{{background:linear-gradient(160deg,{a},{b} 45%,{c} 80%)}}.bk i{{position:absolute;border-radius:50%}}
.ph{{position:absolute;left:470px;top:0;width:610px;height:900px;object-fit:cover;object-position:50% 15%;-webkit-mask:linear-gradient(90deg,transparent,#000 34%),linear-gradient(180deg,#000 72%,transparent);-webkit-mask-composite:source-in;filter:saturate(1.12) contrast(1.04)}}
.hd{{position:absolute;left:52px;top:120px;width:520px}}.k{{font-size:46px;font-weight:800;letter-spacing:3px;white-space:nowrap;text-shadow:0 4px 16px #0009}}.hd .a{{font-size:122px;line-height:1.14}}.ag{{display:inline-block;background:#ffc53d;color:#3a0a2e;font:400 54px/1.1 Anton;padding:12px 28px 14px;border-radius:18px;margin-top:22px;box-shadow:0 0 50px #ffc53d88}}
.sh{{position:absolute;inset:660px 0 0;background:linear-gradient(180deg,transparent,#12061fee 26%,#12061f)}}.kn{{position:absolute;left:52px;top:776px;font-weight:800;letter-spacing:6px;color:#ffc53d;font-size:26px}}
.fs{{position:absolute;left:52px;right:52px;top:826px;display:flex;justify-content:{'space-between' if k == 4 else 'flex-start'};gap:22px}}.fs img{{width:{228 if k == 4 else 250}px;aspect-ratio:2/3;object-fit:cover;border-radius:16px;box-shadow:0 14px 34px #000a;border:2px solid #ffffff40}}</style><div class=bk>{bok}</div><img class=ph src="{img(t['photo'], 'h632')}"><div class=sh></div>
<div class=hd><div class=k>HAPPY BIRTHDAY</div>{''.join(f'<div class="a gold" data-fit>{e(x)}</div>' for x in t['h1'])}<div class=ag>{t['age']} TODAY</div></div><div class=kn>BEST KNOWN FOR</div><div class=fs>{''.join(f'<img src="{img(p, "w500")}">' for p in t['posters'])}</div>{foot(t)}'''


def draw(t):
    """JPEG bytes in the new look. Raises RuntimeError when the browser cannot make it."""
    d = tempfile.mkdtemp(prefix='cinecard-')
    try:
        os.chmod(d, 0o777)
        for f in ('Anton-Regular.ttf', 'Outfit.ttf'):
            shutil.copy(os.path.join(HERE, 'fonts', f), d)
        shutil.copy(os.path.join(HERE, 'card_shot.py'), d)
        with open(d + '/c.html', 'w', encoding='utf-8') as f:
            f.write('<!doctype html><meta charset=utf-8><body>' + {'premiere': premiere, 'top10': top10, 'podium': podium, 'versus': versus, 'birthday': birthday}[t['look']](t))
        r = subprocess.run(['/usr/sbin/runuser', '-u', 'nobody', '--', 'env', '-i', 'PATH=/usr/bin:/bin', 'HOME=' + d, 'PLAYWRIGHT_BROWSERS_PATH=/opt/cine-cards/browsers',
                            '/opt/cine-cards/bin/python', d + '/card_shot.py', d + '/c.html', d + '/c.jpg'], capture_output=True, text=True, timeout=100)
        if r.returncode:
            raise RuntimeError((r.stderr or r.stdout).strip()[-300:])
        with open(d + '/c.jpg', 'rb') as f:
            return f.read()
    except (OSError, subprocess.TimeoutExpired) as x:
        raise RuntimeError(type(x).__name__)
    finally:
        shutil.rmtree(d, ignore_errors=True)
