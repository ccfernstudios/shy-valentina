import fs from 'node:fs'
import assert from 'node:assert/strict'
const read=n=>JSON.parse(fs.readFileSync('content/'+n+'.json','utf8'))
const videos=read('videos'),lists=read('playlists'),names=read('playlist-titles'),music=read('music'),appleName=read('apple-artist')
const esc=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const yt='https://www.youtube.com/@ShyValentina',spot='https://open.spotify.com/artist/3PTFYgYY45lTSfux8cp2ss',apple='https://music.apple.com/us/artist/'+(appleName==='Shy Zennor'?'shy-zennor':'shy-valentina')+'/6775285935'
const play='<svg viewBox="0 0 20 20" width="16" height="16" fill="currentColor" aria-hidden="true"><path d="M4 2L18 10 4 18Z"/></svg>'
const heart='<svg viewBox="0 0 56 42" width="50" height="40" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M1 36C15 37 54 17 49 6C45 -3 29 10 23 20C27 2 7 5 12 19Q16 30 33 40"/></svg>'
const brand='<a href="index.html" class="brand">'+heart+'Shy Valentina</a>'
const links='<div class="actions"><a class="btn" href="'+spot+'">Spotify ↗</a><a class="btn" href="'+apple+'">Apple Music ↗</a></div>'
const credit=appleName==='Shy Zennor'?'<p class="credit">Apple Music lists these releases under Shy Zennor.</p>':''
const ids=new Set(videos.map(v=>v.id))
assert(ids.size&&ids.size===videos.length&&music.length)
function video(v){
 assert(ids.has(v.id)&&/^[\w-]{11}$/.test(v.id)&&/^(?:\d+:)?\d+:\d\d$/.test(v.duration))
 const title=v.title.split('|')[0].replace(/^Shy Valentina - | - Shy Valentina| \(Lyric Video\)/gi,'').replace(/[\p{Extended_Pictographic}\uFE0F]+/gu,'').trim()||v.title
 return `<a class="video" href="https://www.youtube.com/watch?v=${v.id}" aria-label="${esc(v.title)}"><div class="frame"><img src="art/watch-${v.id}.webp" alt="" loading="lazy"><span>${v.duration}</span></div><h3>${esc(title)}</h3></a>`
}
function grid(rows){return '<div class="grid">'+rows.map(video).join('')+'</div>'}
function services(m){
 return '<div class="services">'+['spotify','apple'].filter(k=>m[k]).map(k=>{
 const u=new URL(m[k]);assert(u.protocol==='https:'&&u.hostname===(k==='spotify'?'open.spotify.com':'music.apple.com'))
 return `<a href="${esc(u.href)}">${k==='spotify'?'Spotify':'Apple Music'} ↗</a>`
 }).join('')+'</div>'
}
const date=m=>new Date(m.date+'T00:00:00Z').toLocaleDateString('en-US',{timeZone:'UTC',month:'short',day:'numeric',year:'numeric'})
const cover=m=>m.picture?`<img src="art/${m.picture}.webp" alt="" loading="lazy">`:'<span class="fallback">♪</span>'
const single=m=>`<article>${cover(m)}<div><small>${date(m)}</small><h3>${esc(m.title)}</h3>${services(m)}</div></article>`
function album(m){
 const tracks=m.tracks||[]
 return `<details class="album"><summary>${cover(m)}<div><small>Album · ${date(m)}</small><h2>${esc(m.title)}</h2><span>${tracks.length?'Explore '+tracks.length+' songs':'Listen to the album'}</span></div></summary>${services(m)}<ol>${tracks.map(t=>'<li><div>'+esc(t.title)+services(t)+'</div></li>').join('')}</ol></details>`
}
function playlist([key,items]){
 assert(/^PL[\w-]{10,64}$/.test(key)&&items.length)
 const pic=fs.existsSync('art/playlist-'+key+'.webp')?'playlist-'+key:'watch-'+items[0].id
 return `<details><summary><img src="art/${pic}.webp" loading="lazy" alt=""><div><small>${items.length} video${items.length===1?'':'s'}</small><h3>${esc(names[key])}</h3></div></summary><a class="more" href="https://www.youtube.com/playlist?list=${key}">Play on YouTube ↗</a>${grid(items)}</details>`
}
const pages={'index.html':'Home','watch.html':'Watch','playlists.html':'Playlists','music.html':'Music'}
fs.mkdirSync('dist/art',{recursive:true})
fs.copyFileSync('style.css','dist/style.css')
function page(file,title,desc,body){
 const html=`<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${title}</title><meta name="description" content="${desc}"><meta name="referrer" content="no-referrer"><link rel="canonical" href="https://shyvalentina.com/${file==='index.html'?'':file}"><link rel="stylesheet" href="style.css"></head>
<body><header><div class="wrap">${brand}<nav>${Object.entries(pages).map(([k,v])=>'<a href="'+k+'"'+(file===k?' aria-current="page"':'')+'>'+v+'</a>').join('')}</nav><a class="tube" href="${yt}">${play} YouTube ↗</a></div></header>
<main>${body}</main><footer><div class="wrap">${brand}<p>This site does not collect any information.</p><a href="${yt}">YouTube ↗</a></div></footer></body></html>`
 for(const [,src] of html.matchAll(/src="([^"]+)"/g)){
  assert(/^art\/[\w-]+\.webp$/.test(src))
  fs.copyFileSync(src,'dist/'+src)
 }
 fs.writeFileSync('dist/'+file,html)
}
const row=(title,url,link)=>`<div class="row"><h2>${title}</h2><a class="more" href="${url}">${link} →</a></div>`
const banner=(title,subtitle,extra='')=>`<div class="banner"><div class="wrap"><small>Shy Valentina</small><h1>${title}</h1><p>${subtitle}</p>${extra}</div></div>`
page('index.html','Shy Valentina | Romantic Love Songs & Lyric Videos','Listen to Shy Valentina’s love songs, watch new lyric videos and explore albums on Spotify and Apple Music.',`
<div class="hero"><div class="wrap"><img src="art/shy.webp" alt="Shy Valentina in burgundy velvet"><div class="copy"><small>Love songs for grown-up hearts</small><h1>Shy <em>Valentina</em></h1>
<p>For the late-night calls, the miles between us and the joy of falling in love again.</p><div class="actions"><a class="btn primary" href="music.html">♫ &nbsp; Listen to music</a><a class="btn" href="watch.html">${play} Watch videos</a></div></div></div></div>
<section class="wrap">${row('Newest videos','watch.html','All videos')}${grid(videos.slice(0,3))}</section>
<section class="wrap">${row('Latest releases','music.html','All music')}<div class="singles">${music.slice(0,4).map(single).join('')}</div></section>`)
page('watch.html','Watch Shy Valentina | Official Music & Lyric Videos','Explore Shy Valentina’s newest music videos and sing along with her romantic lyric videos.',banner('Watch','Music and lyric videos, newest first. Select a song to open YouTube.')+'<section class="wrap">'+grid(videos)+'</section>')
page('playlists.html','Shy Valentina | YouTube Playlists','Explore Shy Valentina’s love songs and Christmas playlists in order.',banner('Playlists','Choose a collection to see the videos in playing order.')+'<section class="wrap">'+Object.entries(lists).map(playlist).join('')+'</section>')
page('music.html','Shy Valentina | Albums & Singles on Spotify and Apple Music','Find every Shy Valentina single and explore the songs on Santa, Slide On By with individual streaming links.',banner('Music','Listen on your favorite streaming service.',links+credit)+'<section class="wrap"><h2>Albums</h2>'+music.filter(m=>m.album).map(album).join('')+'</section><section class="wrap"><h2>Singles</h2><div class="singles">'+music.filter(m=>!m.album).map(single).join('')+'</div></section>')
console.log(videos.length,'videos',Object.keys(lists).length,'playlists',music.length,'releases')
