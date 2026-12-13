"""Compile the shared UI with edition-specific artwork and available features."""
from pathlib import Path
import re, shutil, subprocess, tempfile

ROOT=Path(__file__).resolve().parent
SAFE='HARSHIFLIX'
FULL='SHIHARFLIX'

def brand(s,name):
    # Preserve file format identifiers, bridge names and on-disk keys.
    return re.sub(r'\b(?:SceneHub|SCENEHUB)\b(?!-[12]\b|_|\-Body)',name,s)

def neutral_forms(s):
    # Keep the input identifiers used by the shared form controllers.
    s=re.sub(r'<option value="(?:adult|tpdb|stashdb|iafd_manual|sexpositions.club scrape|365_sex_positions_pdf|100_hot_sex_positions_pdf)">[^<]*</option>','',s)
    hidden=['actorsFilterCupSize','actorsFilterFakeBoobs','actorsFilterSameSex','appearanceDocumentedCupSize','tpdbTokenInput','stashdbApiKeyInput','tpdbLookupMode']
    for field in hidden:
        pat=r'<label[^>]*>(?:(?!</label>).)*id="'+field+r'"(?:(?!</label>).)*</label>'
        def inert(m):
            controls=re.findall(r'<input\b[^>]*>|<select\b[^>]*>.*?</select>|<datalist\b[^>]*>.*?</datalist>|<[^ >]+[^>]+id="[^"]+Status"[^>]*>',m[0])
            html=''
            for tag in controls:
                if 'Status"' in tag:html+=tag+'</'+tag[1:].split()[0]+'>'
                elif tag.startswith('<select'):html+=tag.split('>')[0]+'><option value="'+('movies_then_scenes' if field=='tpdbLookupMode' else '')+'"></option></select>'
                else:html+=tag
            return '<div hidden inert style="display:none">'+html+'</div>'
        s,n=re.subn(pat,inert,s)
        assert n==1,field
    s=re.sub('Adult titles use .*?TMDB-style template\\.','The movie template uses TMDB fields.',s)
    s=re.sub('Dropdowns are searchable: type .*?complete value\\.','Type part of a filter value and select a match.',s)
    s=re.sub('Image-based dimensions are approximate\\..*?</p>','Measurements are estimates. Check them against a reliable source.</p>',s)
    s=s.replace('non-explicit, authorized adult','authorized').replace('non-explicit reference images of adults','reference images')
    s=s.replace('Choose TPDB or TMDB','Use TMDB').replace('Chloe Cherry or TPDB site ID','an actor name or TMDB ID')
    s=re.sub(r' No ethnicity, gender identity, cup-size or surgery prediction is performed\.', '', s)
    s=re.sub(r' placeholder="Paste (?:TPDB|StashDB)[^"]*"','',s)
    return s.replace('e.g. Missionary','e.g. Wide shot')

def neutral_controller(s):
    start=s.index('  function extendedSourceControl(query) {')
    end=s.index('\n  }',start)
    s=s[:start]+"""  function extendedSourceControl(){
    const node=document.createElement('span');
    node.hidden=true;
    return node;
  }"""+s[end+4:]
    s=re.sub(r'<option value="(?:adult|stashdb)">[^<]*</option>','',s)
    s=re.sub(r'    adult: \{\n.*?(?=    mainstream: \{\n)','',s,flags=re.S)
    s=s[:s.index('  async function repairTpdbCastAliases')] + s[s.index('  async function resetAppliedMetadataPaths'):]
    s=re.sub(r'<button [^>]*data-meta-repair-cast-path="[^"]*">.*?</button>','',s)
    s=re.sub(r"const metadataLabel = folder.has_tpdb .*?;", "const metadataLabel = folder.has_tmdb ? 'TMDB metadata present' : 'Local metadata present';",s)
    s=s.replace("customMovie.content_type === 'mainstream' ? 'Mainstream · custom/TMDB-style' : 'Adult · custom/TPDB-style'","'Custom movie metadata'")
    s=s.replace("|| 'tpdb'","|| 'tmdb'").replace("|| 'TPDB'","|| 'TMDB'")
    s=s.replace("cfg.default_provider || 'tmdb'", "'tmdb'")
    s=s.replace(" : 'adult'", " : 'mainstream'").replace("|| 'adult'", "|| 'mainstream'")
    s=s.replace("const provider = String(profile.provider || 'Provider').toUpperCase();", """const provider = profile.provider?.toLowerCase()==='tmdb'?'TMDB':'Local';
      const excluded=/tpdb|theporn|iafd|stashdb|cup size|fake boobs|same.sex only|bra size|adult|explicit|extras links/i;
      Object.assign(profile,{fields:(profile.fields||[]).filter(row=>!excluded.test(row.label+' '+row.value)),
        message:excluded.test(profile.message)?'':profile.message,
        profile_url:excluded.test(profile.profile_url)?'':profile.profile_url});""")
    s=s.replace("status === 'HAS_TPDB' || ","")
    return s.replace('Open IAFD search','Search the provider').replace('100 Hot PDF archive','Imported archive')

def web_edition(folder,name,mobile=False):
    icon='android' if mobile else ('kailash' if name==SAFE else 'everest')
    with tempfile.TemporaryDirectory() as scratch:
        subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(ROOT/'windows/icons.ps1'),
                        '-Source',str(ROOT/'art'/(icon+'.png')),'-Out',scratch],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        shutil.copyfile(Path(scratch)/'128.png',folder/'brand.png')
        if mobile:shutil.copyfile(Path(scratch)/'256.png',folder.parent.parent/'launcher.png')
    (folder/'position-links.json').write_text('{}','utf8')
    for f in folder.iterdir():
        if f.name not in {'app.js','app.css','index.html','position-index.js','enhancement.js','player-settings.js','fx2.js','workspace-ui.js'}:continue
        s=f.read_text('utf-8-sig')
        if name==SAFE:
            if f.name=='index.html':s=neutral_forms(s)
            if f.name=='app.js':s=neutral_controller(s)
            s=s.replace('TPDB/TMDB','TMDB').replace('Sex type','Shot type').replace('Stimulation','Movement').replace('Penetration','Framing').replace('Extra play','Additional tags')
            # Keep field IDs and selectors stable.
            s=s.replace('positionMovementInput','positionStimulationInput').replace('positionFramingInput','positionPenetrationInput')
        if f.name=='index.html':
            s=s.replace('<span class="brand-mark">S</span><span>SCENE<span class="brand-light">HUB</span></span>',
                '<img src="/static/brand.png" width="38" height="38" alt="" style="border-radius:10px"><span>'+name[:-4]+'<span class="brand-light">FLIX</span></span>')
            s=s.replace('</head>','<link rel="icon" href="/static/brand.png"></head>')
        f.write_text(brand(s,name),encoding='utf8',newline='\n')
