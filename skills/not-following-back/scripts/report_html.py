"""Self-contained HTML page with tabs of account lists. No scripts or images load from the internet;
"done" ticks are saved in the browser's own localStorage only."""
import html
import json

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>__TITLE__</title>
<style>
:root{--bg:#fafafa;--card:#fff;--ink:#1d1d1f;--mute:#6e6e73;--line:#e5e5ea;--acc:#c13584}
@media (prefers-color-scheme:dark){:root{--bg:#111;--card:#1c1c1e;--ink:#f5f5f7;--mute:#a1a1a6;--line:#2c2c2e}}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:20px 16px 8px;max-width:820px;margin:auto}h1{font-size:22px;margin:0 0 4px}.sub{color:var(--mute);font-size:13px}
nav{display:flex;gap:6px;flex-wrap:wrap;max-width:820px;margin:8px auto;padding:0 16px}
nav button{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:999px;padding:6px 12px;font:inherit;cursor:pointer}
nav button.on{background:var(--acc);border-color:var(--acc);color:#fff}
.bar{max-width:820px;margin:8px auto;padding:0 16px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
input[type=search]{flex:1;min-width:180px;padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink);font:inherit}
.bar button{padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink);font:inherit;cursor:pointer}
main{max-width:820px;margin:0 auto 40px;padding:0 16px}.note{color:var(--mute);font-size:13px;margin:6px 0 10px}
ul{list-style:none;margin:0;padding:0;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
li{display:flex;align-items:center;gap:10px;padding:9px 12px;border-top:1px solid var(--line)}li:first-child{border-top:0}
li a{color:var(--ink);font-weight:600;text-decoration:none;flex:1;word-break:break-all}li a:hover{text-decoration:underline}
li .d{color:var(--mute);font-size:12px;white-space:nowrap}li.done a{text-decoration:line-through;color:var(--mute)}
.empty{padding:16px;color:var(--mute)}footer{max-width:820px;margin:0 auto 30px;padding:0 16px;color:var(--mute);font-size:12px}
</style></head><body>
<header><h1>__TITLE__</h1><div class="sub">__SUB__</div></header>
<nav id="tabs"></nav>
<div class="bar"><input type="search" id="q" placeholder="Search usernames"><button id="copy">Copy list</button><button id="hide">Hide done</button></div>
<main><div class="note" id="note"></div><ul id="list"></ul></main>
<footer>Made from your own data export on your own computer. Nothing on this page loads from the internet. Ticks are saved only in this browser. Made with the not-following-back skill by Lorch Labs.</footer>
<script id="data" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent);const KEY='nfb:'+D.id;
let done=JSON.parse(localStorage.getItem(KEY)||'{}'),tab=D.tabs[0]?D.tabs[0].key:null,hide=false;
const $=s=>document.querySelector(s);
function tabs(){const n=$('#tabs');n.innerHTML='';for(const t of D.tabs){const b=document.createElement('button');b.textContent=t.label+' ('+t.rows.length+')';if(t.key===tab)b.className='on';b.onclick=()=>{tab=t.key;tabs();draw()};n.appendChild(b)}}
function cur(){return D.tabs.find(t=>t.key===tab)||{rows:[],note:''}}
function draw(){const t=cur(),q=$('#q').value.trim().toLowerCase(),ul=$('#list');$('#note').textContent=t.note||'';ul.innerHTML='';
let n=0;for(const r of t.rows){if(q&&!r.u.toLowerCase().includes(q))continue;const k=t.key+':'+r.u;if(hide&&done[k])continue;n++;
const li=document.createElement('li');if(done[k])li.className='done';const c=document.createElement('input');c.type='checkbox';c.checked=!!done[k];c.title='Mark done';
c.onchange=()=>{if(c.checked)done[k]=1;else delete done[k];localStorage.setItem(KEY,JSON.stringify(done));li.className=c.checked?'done':''};
const a=document.createElement('a');a.href=r.h;a.target='_blank';a.rel='noopener noreferrer';a.textContent=r.u;
const d=document.createElement('span');d.className='d';d.textContent=r.d||'';li.append(c,a,d);ul.appendChild(li)}
if(!n){ul.innerHTML='<li class="empty">Nobody here.</li>'}}
$('#q').oninput=draw;$('#hide').onclick=()=>{hide=!hide;$('#hide').textContent=hide?'Show done':'Hide done';draw()};
$('#copy').onclick=()=>{const t=cur();navigator.clipboard&&navigator.clipboard.writeText(t.rows.map(r=>r.u).join('\\n'));$('#copy').textContent='Copied';setTimeout(()=>$('#copy').textContent='Copy list',1200)};
tabs();draw();
</script></body></html>"""


def render(title, subtitle, tabs, page_id):
    """tabs: [(key, label, note, [Account])]"""
    data = {"id": page_id, "tabs": [{"key": k, "label": l, "note": n, "rows": [
        {"u": a.username, "h": a.href if a.href.startswith("https://") else "", "d": a.followed_at.date().isoformat() if a.followed_at else ""}
        for a in rows]} for k, l, n, rows in tabs]}
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return (PAGE.replace("__TITLE__", html.escape(title)).replace("__SUB__", html.escape(subtitle))
            .replace("__DATA__", blob))
