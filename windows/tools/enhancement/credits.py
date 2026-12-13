"""Read-only cast index shared by the desktop bridge and phone gateway."""

def build_index(directory):
 # Read indexed cast in one pass. Avoid probing every movie folder or
 # opening a provider profile for every credit when browsing the library.
 import hashlib,re,json,sqlite3
 root=directory/'data/scenehub/.scenehub'
 catalog=sqlite3.connect((root/'library.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)
 def portrait_key(value):
  return re.sub(r'[\W_]+','_',value.lower()).strip('_')
 profiles=root/'actor-profiles'
 files=list(profiles.iterdir()) if profiles.is_dir() else []
 photos={portrait_key(p.stem) for p in files if p.suffix.lower() in ('.jpg','.jpeg','.webp','.png')}
 metadata={portrait_key(p.stem) for p in files if p.suffix.lower()=='.json'}
 # An unindexed short name can have an alias in the server's portrait
 # resolver. Request only its own ID, never another person's image path.
 prefixes={s[:i] for s in photos for i,c in enumerate(s) if c=='_'}
 credits={}
 for movie,raw in catalog.execute('select id,actors_json from movies order by title collate nocase,id'):
  for member in json.loads(raw or '[]') or []:
   name=str((member.get('name') if isinstance(member,dict) else member) or '').strip()
   if not name:continue
   key=name.lower()
   if key not in credits:
    ident=hashlib.sha256(key.encode('utf8')).hexdigest()[:20]
    credits[key]=dict(id=ident,name=name,movies=[],photo_url=None)
   actor=credits[key]
   if actor['photo_url']:
    if not actor['movies'] or actor['movies'][-1]!=movie:actor['movies'].append(movie)
    continue
   slug=portrait_key(name)
   if slug in photos or (slug not in metadata and slug in prefixes) or (isinstance(member,dict) and member.get('thumb_path')):
    actor['photo_url']='/api/actors/'+actor['id']+'/photo'
   if not actor['movies'] or actor['movies'][-1]!=movie:actor['movies'].append(movie)
 catalog.close()
 gallery=root/'actor-image-library'
 empty=not gallery.exists() or not any(p.name!='categories.json' for p in gallery.iterdir())
 return dict(actors=[credits[k] for k in sorted(credits)],galleryEmpty=empty)
