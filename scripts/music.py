"""Build a local catalogue from the public Shy Valentina artist listings."""
import html
import json
import re
import unicodedata
from datetime import datetime, timezone, date
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlsplit

from apple_catalog import APPLE, catalogue, apple_id
SPOT = '3PTFYgYY45lTSfux8cp2ss'
ARTIST = 'https://open.spotify.com/artist/' + SPOT
CATALOG = Path('content/music.json')
TODAY = datetime.now(timezone.utc).date()


def fetch(url):
    with urlopen(url, timeout=10) as r:
        data = r.read(3_000_001)
        if len(data) > 3_000_000:
            raise ValueError('Response too large')
        return data


def name(title):
    return re.sub(r'[^\w]', '', unicodedata.normalize('NFKC', title).casefold())


def add(rows, service, url, title, day, album):
    if not title.strip() or date.fromisoformat(day) > TODAY:
        return None
    for r in rows:
        if r.get(service) == url:
            return r
    hits = [r for r in rows if r['album'] == album and name(r['title']) == name(title)]
    if len(hits) > 1 or (hits and hits[0]['title'] != title):
        hits = [r for r in hits if r['date'] == day]
    if len(hits) == 1 and service not in hits[0]:
        item = hits[0]
    else:
        item = dict(title=title.strip(), date=day, album=album)
        rows.append(item)
    item[service] = url
    return item


def apple(rows):
    existing = {apple_id(urlsplit(r['apple'])):r['apple'] for r in rows if r.get('apple')}
    album_tracks = {}
    releases = catalogue(fetch,rows,album_tracks)
    if releases:
        Path('content/apple-artist.json').write_bytes(json.dumps(releases[0]['artistName']).encode())
    for a in releases:
        if a.get('artistId') != APPLE or a.get('artistName') not in ('Shy Zennor','Shy Valentina'):
            continue
        url = a['collectionViewUrl'].split('?')[0]
        if apple_id(urlsplit(url)) != a['collectionId']:
            continue
        url = existing.get(a['collectionId'],url)
        if not re.fullmatch(r'https://music\.apple\.com/us/album/[^/?#"<>]+/\d+', url):
            continue
        title = re.sub(r' - (Single|EP)$', '', a['collectionName'])
        r = add(rows, 'apple', url, title, a['releaseDate'][:10], a['trackCount'] > 1)
        if r and a['collectionId'] in album_tracks:
            songs = album_tracks[a['collectionId']]
            merge_tracks(r, 'apple', [(t['trackName'], url+'?i='+str(int(t['trackId']))) for t in songs])
        if not r or r.get('picture'):
            continue
        source = a.get('artworkUrl100','')
        if not re.fullmatch(r'https://is\d+-ssl\.mzstatic\.com/image/thumb/[^?#]+/100x100bb.jpg',source):
            continue
        try:
            art = fetch(source.replace('/100x100bb.jpg','/440x440bb.webp'))
            if art[:4] == b'RIFF' and art[8:12] == b'WEBP' and len(art) == 8+int.from_bytes(art[4:8],'little') and 1500 < len(art) < 600000:
                key = 'release-'+str(int(a['collectionId']))
                Path('art',key+'.webp').write_bytes(art)
                r['picture'] = key
        except OSError:
            print('Will retry the cover on the next run')


def release_ids(rows):
    index = Path('content/spotify-list.json')
    previous = json.loads(index.read_bytes()) if index.exists() else {}
    saved = {key for group in previous.values() for key in group}
    known = {r['spotify'].split('/')[-1] for r in rows if r.get('spotify')}
    ids = set()
    try:
        from discography import scan
        groups = scan(ARTIST)
        ids = set().union(*groups.values())
        print('Full Spotify scan:',len(ids),'releases')
        if (known | saved) - ids:
            raise ValueError('Some existing releases were absent')
        index.write_bytes((json.dumps(groups,indent=2)+'\n').encode())
    except Exception as error:
        # Keep working from the last full scan if the public player is down.
        print('::warning::Full Spotify scan incomplete, retrying next run:',type(error).__name__)
        ids.update(saved)
        try:
            page = fetch(ARTIST).decode()
            if 'Shy Valentina' in page:
                ids.update(re.findall(r'/album/([A-Za-z0-9]{22})\b',page))
        except OSError:
            pass
    if not ids:
        raise ValueError('No public Spotify releases found')
    return sorted(ids)


def merge_tracks(row, service, entries):
    """Keep album order and match titles, even if the services reorder songs."""
    old = row.get('tracks', [])
    if not entries or len(entries) < len(old) or len({url for _,url in entries}) != len(entries):
        return
    pending = list(old)
    merged = []
    for i,(title,url) in enumerate(entries):
        matches = [t for t in pending if t.get(service) == url]
        if not matches:
            matches = [t for t in pending if name(t['title']) == name(title)]
        if len(matches)>1:
            matches = [old[i]] if i<len(old) and old[i] in matches else []
        item = matches[0] if matches else {}
        if item:
            pending.remove(item)
        track = dict(title=item.get('title',title))
        for key in ('apple','spotify'):
            if key == service:
                track[key] = url
            elif key in item:
                track[key] = item[key]
        merged.append(track)
    if pending:
        print('::warning::Track names differ. Keeping previously verified links.')
        return
    row['tracks'] = merged


def spotify_tracks(row):
    url = row.get('spotify')
    if not row['album'] or not url:
        return
    if row.get('tracks') and all(t.get('spotify') for t in row['tracks']):
        return
    page = fetch(url).decode()
    if f'name="music:musician" content="{ARTIST}"' not in page:
        return
    order = re.findall(r'<meta name="music:song" content="https://open\.spotify\.com/track/([a-zA-Z0-9]{22})"',page)
    labels = {key:html.unescape(re.sub('<[^>]+>','',text)).strip()
              for key,text in re.findall(r'<a [^>]*href="/track/([a-zA-Z0-9]{22})"[^>]*>(.*?)</a>',page,re.S)}
    if order and all(labels.get(key) for key in order):
        merge_tracks(row,'spotify',[(labels[key],'https://open.spotify.com/track/'+key) for key in order])


def spotify(rows):
    known = {r.get('spotify') for r in rows}
    for key in release_ids(rows):
        url = 'https://open.spotify.com/album/'+key
        if url in known:
            continue
        try:
            s = fetch(url).decode()
        except OSError:
            print('Will retry Spotify release',key)
            continue
        tags = dict(re.findall(r'<meta (?:name|property)="([^"]+)" content="([^"]*)"',s))
        if tags.get('music:musician') != ARTIST:
            continue
        match = re.fullmatch(r'(?:Listen to )?(.+) - (Single|Album|EP) by Shy Valentina \| Spotify',html.unescape(tags.get('og:title','')))
        if not match or not tags.get('music:release_date'):
            continue
        add(rows,'spotify',url,match[1],tags['music:release_date'][:10],match[2]!='Single')
    for row in rows:
        try:
            spotify_tracks(row)
        except OSError:
            print('::warning::Spotify track list unavailable. Will retry next run.')


def refresh():
    rows = json.loads(CATALOG.read_bytes()) if CATALOG.exists() else []
    success = 0
    for service in (apple, spotify):
        try:
            service(rows)
            success += 1
        except (OSError, KeyError, IndexError, ValueError) as e:
            print('::warning::Retrying',service.__name__,'next time:',type(e).__name__)
    if not success:
        raise RuntimeError('Neither listing was available. Keeping previous catalogue.')
    rows.sort(key=lambda r:(r['date'],r['title']), reverse=True)
    CATALOG.write_bytes((json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode())
    print(len(rows),'releases,',sum('spotify' in r for r in rows),'Spotify,',sum('apple' in r for r in rows),'Apple Music')


if __name__ == '__main__':
    refresh()

