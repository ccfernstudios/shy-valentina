"""Combine Apple's full artist shelves with public collection and track lookups."""
import json
import re
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

APPLE = 6775285935
ARTIST = f'https://music.apple.com/us/artist/shy-zennor/{APPLE}'
INDEX = Path('content/apple-list.json')


def apple_id(link):
    match = re.fullmatch(r'/us/album/[^/]+/(\d+)/?',link.path)
    if link.hostname == 'music.apple.com' and match:
        return int(match[1])


def scan_shelves():
    from discography import sync_playwright, scroll_releases
    with sync_playwright() as engine:
        browser = engine.chromium.launch(channel='chrome')
        try:
            page = browser.new_page(viewport={'width':1440,'height':1100},locale='en-US')
            page.set_default_timeout(10000)
            page.goto(ARTIST, wait_until='load', timeout=18000)
            main = page.locator('main')
            main.get_by_role('heading', name=re.compile('^Shy (Zennor|Valentina)$'),exact=True).wait_for()
            # The storefront needs time to activate its expanded shelf controls.
            page.wait_for_timeout(3000)
            found = {}
            expand = []
            for label in ('Albums','Singles & EPs'):
                heading = main.get_by_role('heading',name=label,exact=True)
                heading.wait_for()
                if heading.locator('a,button').count():
                    expand.append(label)
                    continue
                links = heading.evaluate("""h=>{
                    while(h && !h.querySelector('a[href*="/album/"]'))h=h.parentElement;
                    if(!h || h.querySelectorAll('h2').length>1) return [];
                    return [...h.querySelectorAll('a[href*="/album/"]')].map(a=>a.href)
                }""")
                found[label] = {apple_id(urlsplit(h)) for h in links} - {None}
            for i,label in enumerate(expand):
                if i:
                    page.goto(ARTIST,wait_until='load',timeout=18000)
                    page.wait_for_timeout(3000)
                heading = main.get_by_role('heading',name=label,exact=True)
                heading.locator('a,button').first.click()
                main.get_by_role('heading',name=re.compile('^Shy (Zennor|Valentina)$'),exact=True).wait_for(state='hidden')
                main.locator('a[href*="/album/"]').first.wait_for()
                found[label] = set(scroll_releases(page,main,monotonic()+30,apple_id))
            if not all(found.values()):
                raise ValueError('Incomplete Apple Music shelf')
            return found
        finally:
            browser.close()


def lookup(fetch,ids,entity):
    query = ','.join(map(str,ids))
    url = f'https://itunes.apple.com/lookup?id={query}&entity={entity}&limit=200&country=us'
    return json.loads(fetch(url))['results']


def ours(item):
    return item.get('artistId') == APPLE and item.get('artistName') in ('Shy Zennor','Shy Valentina')


def catalogue(fetch, rows, album_tracks=None):
    previous = json.loads(INDEX.read_bytes()) if INDEX.exists() else {}
    saved = {int(key) for key in previous}
    known = {apple_id(urlsplit(r['apple'])) for r in rows if r.get('apple')} - {None}
    releases = {}
    try:
        for a in lookup(fetch,[APPLE],'album'):
            if ours(a) and a.get('wrapperType') == 'collection':
                releases[a['collectionId']] = a
    except (OSError, KeyError, ValueError):
        print('::warning::Artist lookup unavailable. Checking public shelves.')
    try:
        shelves = scan_shelves()
    except Exception as error:
        print('::warning::Apple Music shelves incomplete. Preserving index:',type(error).__name__)
        shelves = {}
    visible = set().union(*shelves.values())
    targets = sorted(visible | known | saved | set(releases))
    tracks = {}
    songs = {}
    # Request the track list by release, so an artist-wide results limit
    # cannot truncate older songs. Ignore other artists and unreleased tracks.
    for offset in range(0,len(targets),35):
        batch = targets[offset:offset+35]
        try:
            results = lookup(fetch,batch,'song')
            for item in results:
                key = item.get('collectionId')
                if key not in batch or not ours(item):
                    continue
                if item.get('wrapperType') == 'collection':
                    releases[key] = item
                elif item.get('kind') == 'song':
                    tracks.setdefault(key,set()).add(int(item['trackId']))
                    songs.setdefault(key,{})[item['trackId']] = item
        except (OSError, ValueError, KeyError):
            print('::warning::Apple track lookup interrupted. Retrying next run.')
    if not releases:
        raise ValueError('No verified Apple releases')
    if album_tracks is not None:
        for key, items in songs.items():
            if key in releases and len(items) == releases[key]['trackCount'] and len(items)>1:
                album_tracks[key] = sorted(items.values(),key=lambda t:(t.get('discNumber',1),t['trackNumber']))
    complete = bool(visible) and (known | saved | visible | set(releases)) <= set(tracks)
    complete = complete and all(k in releases and len(tracks[k]) == releases[k]['trackCount']
                                and set(previous.get(str(k),[])) <= tracks[k] for k in targets)
    if complete:
        index = {str(k):sorted(tracks[k]) for k in targets}
        INDEX.write_bytes((json.dumps(index,indent=2)+'\n').encode())
        print('Apple Music:',len(index),'releases,',sum(map(len,index.values())),'songs')
    else:
        print('::warning::Apple Music check incomplete. Keeping previous complete list.')
    return list(releases.values())
