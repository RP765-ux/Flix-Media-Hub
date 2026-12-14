"""Exercise the shared movie template against every built-in skin in headless Edge.
Run python -B tests/movie_cards.py after installing Playwright. No account required.
Pass a build's static directory instead of web to check its packaged assets.
"""
import argparse
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
args = argparse.ArgumentParser()
args.add_argument('folder', type=Path, nargs='?', default=ROOT/'web')
args.add_argument('--screens', type=Path)
options = args.parse_args()
folder = options.folder
code = (folder/'app.js').read_text('utf-8-sig')
def block(first, last):
    start = code.index(first)
    return code[start:code.index(last, start)]

styles = re.findall(r'href="/static/([\w.-]+\.css)', (folder/'index.html').read_text('utf-8-sig'))
css = '\n'.join((folder/file).read_text('utf-8-sig') for file in styles)
assert 'movie-cards.css' in styles
mobile = 'android.css' in styles
js = '\n'.join([
    "const state = {movieFavouriteIds: new Set([2])}, MOVIE_POSTER_PLACEHOLDER = '';",
    block('function fmtHours(', '\n  }')+'\n}',
    block('function escapeHtml(', '\n  }')+'\n}',
    block('const SCENEHUB_THEME_PALETTES', 'let sceneHubPluginCache'),
    block('const SCENEHUB_SKINS', 'function getSkinPairPaletteEnabled'),
    block('function sceneCountLabel(', 'function attachCardEvents'),
    """window.skins = SCENEHUB_SKINS;
    window.renderSkin = (skin, theme) => {
        const root = document.documentElement;
        root.dataset.scenehubSkin=skin;
        root.dataset.scenehubTheme=theme;
        for(const [name,value] of Object.entries(SCENEHUB_THEME_PALETTES[theme]))
            root.style.setProperty('--'+name, value);
    };
    const samples = [
        ['Over the Ridge', 200, 300, '#005c83', '#efbb8b'],
        ['The Last Days of Summer on the Coast', 320, 180, '#472f78', '#ff9061'],
        ['Northern Lights', 260, 260, '#0d3b55', '#2ac4a3'],
        ['Echoes', 160, 340, '#3a2641', '#ee8387'],
        ['A_Long_Unbroken_Title_That_Needs_To_Wrap', 200, 300, '#123365', '#3e81ef']
    ];
    movieGrid.innerHTML=samples.map(([title,w,h,a,b],i)=>buildCard({
        id:i+1, title, year:2025-i, scene_count: i+1, total_watch_seconds:i%2?600:0,
        poster_url:'data:image/svg+xml,'+encodeURIComponent(
          `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 300" width="${w}" height="${h}" preserveAspectRatio="none">
          <defs><linearGradient x2="0" y2="1" id="g"><stop stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs>
          <rect width="200" height="300" fill="url(#g)"/><circle cx="125" cy="142" r="52" fill="#fff1cd"/>
          <path fill="${a}" d="M0 210 85 125 150 190 200 152V300H0"/><path fill="#10172e" d="M0 188 85 233 153 174 200 199V300H0"/>
          <rect x="1" y="1" width="198" height="298" stroke="white" stroke-width="2" fill="none"/>
          </svg>`)
    })).join('');
    for (const img of movieGrid.querySelectorAll('img')) {img.loading='eager';img.src=img.dataset.posterUrl;}
    """ ])
check = """() => {
    const errors=[];
    const rect = e=>e.getBoundingClientRect();
    const canvas = document.createElement('canvas').getContext('2d',{willReadFrequently:true});
    function luma(c){
        canvas.fillStyle=c;canvas.fillRect(0,0,1,1);
        return [.2126,.7152,.0722].reduce((sum,k,i)=>{
            const v=canvas.getImageData(0,0,1,1).data[i]/255;
            return sum+k*(v<=.04045?v/12.92:((v+.055)/1.055)**2.4);
        },.05)
    }
    const cards=[...document.querySelectorAll('.movie-card')];
    for (const [i,card] of cards.entries()) {
        const q=s=>card.querySelector(s), img=q('img'), frame=q('.poster-frame'), title=q('.card-title');
        const css=getComputedStyle(img), r=rect(img), bounds=rect(card);
        if(css.objectFit!=='contain'||css.transform!=='none'||!img.naturalWidth||!r.width||
           Math.abs(r.height/r.width-1.5)>.02||rect(frame).height+1<r.height||
           r.bottom>rect(title).top||r.left<bounds.left||r.right>bounds.right) errors.push(i+' artwork');
        if(getComputedStyle(title).whiteSpace==='nowrap'||parseFloat(getComputedStyle(title).fontSize)<14) errors.push(i+' text');
        const bg=luma(getComputedStyle(card).backgroundColor);
        for(const node of [title,q('.card-subtitle'),q('.card-mini-play'),q('.movie-favourite-btn')]){
            const b=rect(node), fg=luma(getComputedStyle(node).color);
            if(b.left<bounds.left||b.right>bounds.right+1||b.bottom>bounds.bottom+1||!b.height) errors.push(i+' bounds '+node.className);
            if(node.tagName!=='BUTTON'&&Math.max(bg/fg,fg/bg)<4.5) errors.push(i+' contrast '+node.className);
        }
        if(rect(q('.card-mini-play')).right>rect(q('.movie-favourite-btn')).left) errors.push(i+' buttons');
    }
    if(!cards[0].textContent.includes('1 scene')||cards[0].textContent.includes('1 scenes')) errors.push('scene label');
    return errors;
}"""

with sync_playwright() as engine:
    browser=engine.chromium.launch(channel='msedge',headless=True)
    page=browser.new_page(has_touch=mobile)
    page.set_content('<!doctype html><style>'+css+'</style><main id="homeView" data-browse="movies" style="padding:16px"><div class="movie-grid" id="movieGrid"></div></main>')
    page.add_script_tag(content=js)
    page.evaluate("Promise.all([...document.images].map(i=>i.decode()))")
    skins=page.evaluate("skins")
    assert len(skins)>=13
    failures=[]
    count=0
    for width in ([320,390,768] if mobile else [1024,1440,1920]):
        page.set_viewport_size({'width':width, 'height':1300})
        for skin in skins:
            name=skin['id']
            for theme in dict.fromkeys([skin['recommendedTheme'],'light','high-contrast']):
                page.evaluate('([n,t])=>renderSkin(n,t)',[name,theme])
                page.locator('.movie-card').first.hover()
                errors=page.evaluate(check)
                if errors:failures.append((width,name,theme,errors))
                count+=1
                if options.screens and width in [390,1440] and theme==skin['recommendedTheme'] and name in ('classic','glassfin-prism','stream-netflix','stream-apple'):
                    options.screens.mkdir(parents=True,exist_ok=True)
                    page.locator('#movieGrid').screenshot(path=options.screens/f'{name}-{width}.png')
    browser.close()
    print(folder, count, 'layouts,', len(failures), 'failures')
    assert not failures, failures[:3]
