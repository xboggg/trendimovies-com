#!/usr/bin/env python3
"""Turns one HTML file into a 1080x1350 JPEG. Run with /opt/cine-cards/bin/python. Usage: card_shot.py in.html out.jpg"""
import sys
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(args=['--no-sandbox'])               # runs as "nobody", and only opens our own page
    g = b.new_page(viewport={'width': 1080, 'height': 1350})
    g.goto('file://' + sys.argv[1], wait_until='networkidle', timeout=45000)
    ok = g.evaluate("""async () => {
        await document.fonts.ready;
        for (const e of document.querySelectorAll('[data-fit]')) {          // shrink the text until it fits its box
            let s = parseFloat(getComputedStyle(e).fontSize); const min = s * 0.42;
            while ((e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > (+e.dataset.fit || 1e9)) && s > min) e.style.fontSize = (s -= 1) + 'px';
            if (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > (+e.dataset.fit || 1e9)) return 'text does not fit: ' + e.textContent;
        }
        if (!document.fonts.check('40px Anton') || !document.fonts.check('40px Outfit')) return 'font missing';
        const bad = [...document.images].find(i => !i.naturalWidth); return bad ? 'picture missing: ' + bad.src : '';
    }""")
    if ok:
        sys.exit(ok)
    g.screenshot(path=sys.argv[2], type='jpeg', quality=93)
    b.close()
