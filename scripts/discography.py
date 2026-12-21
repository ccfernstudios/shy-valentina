"""Read the public release links, including rows loaded only while scrolling."""
import re
from time import monotonic
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

# Spotify removes older rows from the document while scrolling. Read each
# viewport before moving onwards, with overlap and a settling period at the end.
VIEW = """main => {
    let pane = main;
    while (pane && !['scroll','auto'].includes(getComputedStyle(pane).overflowY))
        pane = pane.parentElement;
    if (!pane || !pane.clientHeight) throw Error('Release list unavailable');
    const links = [...main.querySelectorAll('a[href*="/album/"]')].map(a => a.href);
    return [links, pane.scrollTop, pane.clientHeight, pane.scrollHeight];
}"""
ADVANCE = """main => {
    let pane = main;
    while (pane && !['scroll','auto'].includes(getComputedStyle(pane).overflowY))
        pane = pane.parentElement;
    pane.scrollBy(0, Math.floor(pane.clientHeight * 0.72));
}"""


def scan_page(page, artist, category, deadline):
    page.goto(artist+'/discography/'+category, wait_until='domcontentloaded', timeout=20000)
    main = page.locator('main')
    main.locator('a[href*="/album/"]').first.wait_for(timeout=18000)
    page.wait_for_timeout(1800)
    if not main.locator('a[href$="/artist/'+artist.split('/')[-1]+'"]').count():
        raise ValueError('Artist did not match')
    return scroll_releases(page, main, deadline, spotify_id)


def spotify_id(link):
    match = re.fullmatch(r'(?:/intl-[a-z-]+)?/album/([a-zA-Z0-9]{22})/?', link.path)
    if link.hostname == 'open.spotify.com' and match:
        return match[1]


def scroll_releases(page, main, deadline, identify):
    found = set()
    stable_since = None
    previous = None
    while monotonic() < deadline:
        links, top, height, total = main.evaluate(VIEW)
        for href in links:
            key = identify(urlsplit(href))
            if key:
                found.add(key)
        state = (top, total, len(found))
        if top+height >= total-2 and links:
            if previous != state or stable_since is None:
                stable_since = monotonic()
            elif monotonic()-stable_since >= 2:
                if found:
                    return sorted(found)
        else:
            stable_since = None
            main.evaluate(ADVANCE)
        previous = state
        page.wait_for_timeout(350)
    raise TimeoutError('Release list did not finish loading')


def scan(artist):
    with sync_playwright() as engine:
        browser = engine.chromium.launch(channel='chrome')
        try:
            page = browser.new_page(viewport={'width':1440,'height':1300},locale='en-US')
            deadline = monotonic()+85
            try:
                return {'all':scan_page(page,artist,'all',deadline)}
            except Exception:
                return {category:scan_page(page,artist,category,deadline)
                        for category in ('single','album')}
        finally:
            browser.close()

