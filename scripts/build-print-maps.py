#!/usr/bin/env python3
"""Build original static print maps from the cited OpenFreeMap/OpenMapTiles data.
Run with Python + mapbox-vector-tile, shapely. Tiles are optional local input;
with --download obtain the small z14 Edinburgh extract from the exact source URL.
The resulting cartography and OSM-derived data are published with ODbL attribution.
"""
import argparse, collections, gzip, html, json, math, pathlib, re, unicodedata, urllib.request
from mapbox_vector_tile import decode
from shapely.geometry import shape, box, LineString
from shapely.ops import transform
ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=ROOT/'print-maps'
TILES=ROOT/'tiles'
SOURCE='https://tiles.openfreemap.org/planet/20261220_080001_pt/{z}/{x}/{y}.pbf'
N=16384
def world(lat,lon): return ((lon+180)/360*N,(1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*N)
def latlon(x,y): return math.degrees(math.atan(math.sinh(math.pi*(1-2*y/N)))),360*x/N-180
def meters_per_tile(lat): return 40075016.686*math.cos(math.radians(lat))/N
def norm(s):
 s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower().replace('&',' and ')
 return ' '.join(re.sub(r'[^a-z0-9 ]',' ',s).split()).removeprefix('the ')
def esc(s): return html.escape(str(s),quote=True)
def parts(g,kind):
 if g.is_empty:return
 if g.geom_type==kind:yield g
 elif hasattr(g,'geoms'):
  for x in g.geoms:yield from parts(x,kind)
def distance(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])*meters_per_tile(55.946)
def fmt(x):return f'{x:.1f}'
def pathline(coords):
 return 'M'+'L'.join(f'{fmt(x)},{fmt(y)}' for x,y,*_ in coords)
def pathpoly(g):
 return pathline(g.exterior.coords)+'Z'+''.join(pathline(r.coords)+'Z' for r in g.interiors)
def rect_overlap(a,b):return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]
SPECS=[
 ('U','Übersicht',55.9460,-3.1850,4800,1060,680,6,5,500),
 ('D1','Old Town / New Town',55.9497,-3.1902,1410,530,680,4,5,200),
 ('D2','Newington / Southside',55.9400,-3.1775,1580,530,680,4,5,200)]
ROAD={'motorway':(6,'#efca86'),'trunk':(6,'#efca86'),'primary':(5.5,'#f5dba3'),'secondary':(4.5,'#faeabb'),'tertiary':(3.9,'#fff9e6'),'minor':(3.1,'#ffffff'),'service':(1.7,'#ffffff'),'track':(1.2,'#b3a68e'),'path':(1.05,'#8e928a'),'pedestrian':(2.4,'#fbf8eb'),'rail':(2.0,'#7f8586'),'transit':(1.5,'#757f88')}
KEYROADS={norm(x) for x in ['Princes Street','George Street','Queen Street','Castle Street','Lothian Road','High Street','Canongate','Castlehill','Lawnmarket','Cowgate','Grassmarket','North Bridge','South Bridge','Nicolson Street','South Clerk Street','Clerk Street','Newington Road','Dalkeith Road','Priestfield Road','Causewayside','Buccleuch Street','West Crosscauseway','East Crosscauseway','Holyrood Road','St Leonard’s Street','St Leonard’s Hill','Salisbury Road','Royal Terrace','London Road','Leith Street','Broughton Street','Hanover Street','Frederick Street','George IV Bridge','Chambers Street','The Pleasance','Pleasance','Melville Drive','Marchmont Road','Grange Road','Minto Street','West Port','Victoria Street','Market Street','Cockburn Street','Waterloo Place','South Bridge','Regent Road','The Innocent Railway','Duddingston Low Road','Queens Drive','Holyrood Park Road','Braid Place','Ratcliffe Terrace','Mayfield Road','Salisbury Place']}
BASE_LAYERS={'transportation','transportation_name','building','landcover','landuse','park','water','waterway','place','water_name','mountain_peak','poi'}
def read_data():
 arr=[]; named=collections.defaultdict(list)
 for p in sorted(TILES.glob('*.pbf')):
  tx,ty=map(int,p.stem.split('-'));b=p.read_bytes()
  dt=decode(gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b,default_options={'y_coord_down':True})
  for layer,ls in dt.items():
   if layer not in BASE_LAYERS:continue
   ext=ls['extent']
   for f in ls['features']:
    pr=f['properties']; name=pr.get('name',''); geo=f['geometry']
    if layer=='poi' and not (name or pr.get('class')=='bus'):continue
    if layer=='building' and geo['type'] not in ('Polygon','MultiPolygon'):continue
    g=transform(lambda x,y:(tx+x/ext,ty+y/ext),shape(geo))
    if g.is_empty:continue
    arr.append((layer,pr,g))
    if name and g.geom_type=='Point' and layer in ('poi','place','park','mountain_peak','water_name'):
     pt=(g.x,g.y); items=named[norm(name)]
     if not any(distance(pt,x[1])<2 for x in items): items.append((name,pt,pr.get('class',''),pr.get('subclass','')))
 return arr,named
def map_config(spec):
 code,title,lat,lon,wm,w,h,cols,rows,scale=spec
 cx,cy=world(lat,lon);width=wm/meters_per_tile(lat);height=width*h/w
 return dict(id=code,title=title,width=w,height=h,cols=cols,rows=rows,bounds=[cx-width/2,cy-height/2,cx+width/2,cy+height/2],scale_m=scale,scale_px=w*scale/wm,meters_width=wm,asset='print-maps/'+code+'.svg')
def generate(config,features):
 w,h=config['width'],config['height']; x0,y0,x1,y1=config['bounds'];cl=box(x0,y0,x1,y1);sc=w/(x1-x0); detail=config['id']!='U'
 def project(g): return transform(lambda x,y:((x-x0)*sc,(y-y0)*sc),g)
 groups=collections.defaultdict(list); roadlabels=collections.defaultdict(list); regionlabels=[]; stops=[]
 for layer,pr,g in features:
  bx,by,Bx,By=g.bounds
  if bx>x1 or Bx<x0 or by>y1 or By<y0:continue
  # Relevant POI map symbols only: don't clutter background with business names.
  if layer=='poi':
   if g.geom_type=='Point' and pr.get('subclass') in ('bus_stop','tram_stop','station','halt'):
    x,y=project(g).coords[0]
    if 8<x<w-8 and 8<y<h-8:stops.append((x,y,pr.get('name',''),pr.get('subclass')))
   continue
  try: gg=project(g.intersection(cl))
  except Exception:continue
  if gg.is_empty:continue
  c=pr.get('class',''); name=pr.get('name','')
  if layer=='transportation_name' and name:
   if not detail and c not in ('primary','secondary','tertiary','trunk') and norm(name) not in KEYROADS:continue
   if c in ('path','service') and norm(name) not in KEYROADS and not detail:continue
   for ln in parts(gg,'LineString'):
    if ln.length>12:roadlabels[name].append((ln,c))
   continue
  if layer in ('place','mountain_peak','water_name','park') and name and gg.geom_type=='Point':
   if layer=='place' and c not in ('suburb','neighbourhood','quarter','city'):continue
   if layer=='park' and pr.get('rank',10)>3:continue
   if layer=='mountain_peak' and name not in ("Arthur's Seat","Salisbury Crags"):continue
   if layer=='place' and c=='city':continue
   regionlabels.append((name,gg.x,gg.y,layer,c,pr.get('rank',9)));continue
  if layer=='transportation':
   if c not in ROAD:continue
   if c=='service' and not detail and pr.get('service') in ('parking_aisle','driveway'):continue
   if c=='path' and pr.get('subclass')=='cycleway':c='path'
   z=int(pr.get('layer',0)); br=pr.get('brunnel','')
   for ln in parts(gg,'LineString'):
    if ln.length<0.7:continue
    groups[('road',z,br,c)].append(pathline(ln.simplify(.28 if detail else .45).coords))
   continue
  if layer=='waterway':
   for ln in parts(gg,'LineString'):groups[('waterway',)].append(pathline(ln.coords))
   continue
  fill=None;order=0
  if layer=='landcover':
   fill={'grass':'#e0ead8','wood':'#d0e3c9','sand':'#efe7ce','rock':'#e7e5df','farmland':'#e9eadb'}.get(c);order=1
  if layer=='landuse':
   fill={'cemetery':'#e1e9d8','hospital':'#f1e0df','school':'#ede7d7','university':'#eee7d9','industrial':'#e9e5e3','railway':'#e5e2e0'}.get(c);order=0
  if layer=='park':fill='#deead5';order=2
  if layer=='water':fill='#c5dce7';order=3
  if layer=='building':fill='#dcd7ce' if detail else '#e4dfd6';order=4
  if fill:
   for pg in parts(gg,'Polygon'):
    minarea=3 if detail else (22 if layer=='building' else 5)
    if pg.area<minarea:continue
    pg=pg.simplify(.35 if detail else .65,preserve_topology=True)
    for pp in parts(pg,'Polygon'):groups[('fill',order,fill)].append(pathpoly(pp))
 out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><title>{esc(config["title"])} – Edinburgh</title><desc>OpenStreetMap contributors; OpenFreeMap / OpenMapTiles, ODbL. Snapshot 2026-12-20.</desc><rect width="{w}" height="{h}" fill="#f7f5ef"/>']
 for key in sorted(k for k in groups if k[0]=='fill'):
  out.append(f'<path fill="{key[2]}" fill-rule="evenodd" d="{"".join(groups[key])}"/>')
 if groups.get(('waterway',)):out.append(f'<path fill="none" stroke="#99bdca" stroke-width="2" d="{"".join(groups[("waterway",)])}"/>')
 order={v:i for i,v in enumerate(['path','track','service','pedestrian','minor','tertiary','secondary','primary','trunk','motorway','transit','rail'])}
 roadkeys=sorted((k for k in groups if k[0]=='road'),key=lambda k:(k[1],k[2]=='bridge',order[k[3]]))
 out.append('<g fill="none" stroke-linecap="round" stroke-linejoin="round">')
 # Draw casings by elevation, so bridge/tunnel crossings are recognizable.
 for z in sorted(set(k[1] for k in roadkeys)):
  kk=[k for k in roadkeys if k[1]==z]
  for k in kk:
   _,_,br,c=k;sw,col=ROAD[c];sw*=1.17 if detail else 1
   if c not in ('path','track','rail','transit'):
    out.append(f'<path stroke="#bdb9ac" stroke-width="{sw+1:.2f}" opacity="{0.5 if br=="tunnel" else 1}" d="{"".join(groups[k])}"/>')
  for k in kk:
   _,_,br,c=k;sw,col=ROAD[c];sw*=1.17 if detail else 1
   dash=' stroke-dasharray="3 2"' if c in ('path','track') or br=='tunnel' else (' stroke-dasharray="7 2"' if c in ('rail','transit') else '')
   out.append(f'<path stroke="{col}" stroke-width="{sw:.2f}" opacity="{0.6 if br=="tunnel" else 1}"{dash} d="{"".join(groups[k])}"/>')
 out.append('</g>')
 # Bus/tram stops represented at mapped positions, label selected important stops.
 seen=[]
 for x,y,name,c in stops:
  if any(math.hypot(x-a,y-b)<5 for a,b in seen):continue
  seen.append((x,y))
  if detail or name in ('Priestfield Road','Newington Road','South Clerk Street','Princes Street','Waverley Steps','South Bridge','Surgeons\' Hall'):
   out.append(f'<rect x="{x-1.6:.1f}" y="{y-1.6:.1f}" width="3.2" height="3.2" fill="#466f89" stroke="#fff" stroke-width=".45"/>')
 collision=[]
 # Road names, prefer principal streets and long visible segments, allow one repeat across a long road.
 def label(text,x,y,size,angle=0,color='#414846',weight='normal'):
  length=len(text)*size*.54
  rad=math.radians(angle); ww=abs(math.cos(rad))*length+abs(math.sin(rad))*size;hh=abs(math.sin(rad))*length+abs(math.cos(rad))*size
  rect=(x-ww/2-2,y-hh/2-2,x+ww/2+2,y+hh/2+2)
  if rect[0]<5 or rect[1]<5 or rect[2]>w-5 or rect[3]>h-5 or any(rect_overlap(rect,a) for a in collision):return False
  collision.append(rect)
  out.append(f'<text x="{x:.1f}" y="{y:.1f}" transform="rotate({angle:.1f} {x:.1f} {y:.1f})" font-family="Arial, sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="middle" dominant-baseline="central" fill="{color}" stroke="#fff" stroke-width="{1.8 if size<=10 else 2.4}" stroke-linejoin="round" paint-order="stroke">{esc(text)}</text>');return True
 # Prioritize names critical to navigation and avoid labels that exceed short stretches.
 for name,segs in sorted(roadlabels.items(),key=lambda kv:(norm(kv[0]) not in KEYROADS,-max(s[0].length for s in kv[1]))):
  key=norm(name) in KEYROADS
  size=10.4 if detail else (10.4 if key else 8.6)
  if key:size=11.4
  done=0
  for ln,c in sorted(segs,key=lambda s:-s[0].length):
   if done:break
   length=ln.length
   if length<len(name)*size*.34:continue
   for t in (.5,.38,.62,.25,.75):
    center=ln.interpolate(t,normalized=True); span=min(length*.2,max(5,len(name)*size*.22))
    a=ln.interpolate(max(0,t*length-span)); b=ln.interpolate(min(length,t*length+span)); angle=math.degrees(math.atan2(b.y-a.y,b.x-a.x))
    if angle>90:angle-=180
    if angle<-90:angle+=180
    # slight normal offset from line, to leave road visible
    if label(name,center.x,center.y-2.5,size,angle,weight='bold' if key else 'normal'):
     done=1;break
 namedset=set()
 for name,x,y,layer,c,rank in sorted(regionlabels,key=lambda t:(t[3]!='park',t[5])):
  if name in namedset:continue
  if layer=='place' and detail and c=='neighbourhood':continue
  if label(name,x,y,12 if layer=='park' else 11,0,'#4e6d50' if layer=='park' or layer=='mountain_peak' else '#4c626c', 'bold'):
   namedset.add(name)
 # Grid and scale are independent of printed POI overlays. Grid index around every frame.
 cols,rows=config['cols'],config['rows'];out.append('<g stroke="#647883" stroke-width=".65" opacity=".58" stroke-dasharray="5 4">')
 for i in range(1,cols):out.append(f'<path d="M{w*i/cols:.2f},0V{h}"/>')
 for i in range(1,rows):out.append(f'<path d="M0,{h*i/rows:.2f}H{w}"/>')
 out.append('</g><g font-family="Arial,sans-serif" font-weight="bold" font-size="12" fill="#30495b" stroke="#fff" stroke-width="2.7" paint-order="stroke" text-anchor="middle">')
 for i in range(cols):
  x=(i+.5)*w/cols
  out.append(f'<text x="{x:.1f}" y="13">{chr(65+i)}</text><text x="{x:.1f}" y="{h-4}">{chr(65+i)}</text>')
 for i in range(rows):
  y=(i+.5)*h/rows+4
  out.append(f'<text x="8" y="{y:.1f}">{i+1}</text><text x="{w-8}" y="{y:.1f}">{i+1}</text>')
 out.append('</g></svg>')
 (OUT/(config['id']+'.svg')).write_text(''.join(out),encoding='utf-8')
 print(config['id'],len(collision),'labels',len(''.join(out)),'bytes')
# Explicit reviewed name aliases, not fuzzy matches to bus stops or unrelated shops.
# A class restriction is used where the same name occurs at stops or in a shop.
ALIASES={
 'the_abbotsford_bar_restaurant':('Abbotsford','beer'), 'whiski_bar_restaurant':('Whiski','beer'),
 'tipsy_midgie_whisky_bar':('Tipsy Midgie','beer'), 'fortitude_coffee_abbey_mount':('Fortitude Coffee','cafe'),
 'the_original_mosque_kitchen_cafe':('Mosque Kitchen','restaurant'), 'mosque_kitchen_nicolson':('The Mosque Kitchen','restaurant'),
 'nile_valley_cafe':('The Nile Valley','restaurant'), 'oink_victoria_street':('Oink','fast_food'),
 'snax_cafe_west_register_street':('Snax Cafe','cafe'), 'snax_cafe_buccleuch_street':('Snax Cafe','restaurant'),
 'mums_great_comfort_food':("Mum's",'restaurant'), 'the_edinburgh_larder_blackfriars_street':('Edinburgh Larder','cafe'),
 'guajira_caf_coffee':('Guajira','cafe'), 'ting_thai_teviot_place':('Ting Thai Caravan','restaurant'),
 'makars_mash_bar':('Makars Gourmet Mash Bar Company','fast_food'), 'st_giles_cathedral':("St Giles' Cathedral",'place_of_worship'),
 'greyfriars_kirkyard':('Greyfriars Kirkyard','cemetery'), 'greyfriars_kirk':('Greyfriars Kirk','place_of_worship'),
 'canongate_kirk':('Canongate Kirk','place_of_worship'), 'canongate_kirkyard':('Canongate Kirkyard','cemetery'),
 'old_calton_burial_ground':('Old Calton Burial Ground','cemetery'), 'grange_cemetery':('Grange Cemetery','cemetery'),
 'edinburgh_castle':('Edinburgh Castle','castle'), 'st_anthony_s_chapel_ruins':("St Anthony's Chapel",'castle'),
 'surgeons_hall_museum':("Surgeons' Hall Museums",'museum'), 'the_anatomical_museum_university_of_edinburgh':('Anatomical Museum','museum'),
 'museum_of_childhood':('Museum of Childhood','museum'), 'holyrood_park':('Holyrood Park','park'),
 'the_meadows':('The Meadows','park'), 'calton_hill':('Calton Hill','park'), 'arthur_s_seat':("Arthur's Seat",'peak'),
 'duddingston_loch':('Duddingston Loch','lake'), 'princes_street_gardens':('West Princes Street Gardens','park'),
 'blackford_hill':('Blackford Hill','peak'), 'the_cadies_witchery_tours':('The Cadies and Witchery Tours','shop'),
 'holyrood_distillery':('Holyrood Distillery','attraction'), 'the_edinburgh_gin_distillery_and_bar':('Edinburgh Gin','attraction'),
 'black_moon_botanica_thistle':('Black Moon Botanica','shop'), 'museum_magic_fortune_witchcraft':('Museum of Magic, Fortune-Telling and Witchcraft','museum'),
 'the_witchery_by_castle':('The Witchery','restaurant'), 'the_voodoo_rooms':('Voodoo Rooms','bar'),
 'dragonfly_cocktail_bar':('Dragonfly','beer'), 'the_marshmallow_lady':('Marshmallow Lady','shop'),
 'dean_village':('Dean Village','historic'), 'the_booking_office_wetherspoon':('Booking Office','beer'),
 'the_standing_order_wetherspoon':('The Standing Order','beer'), 'worlds_end_pub':("The World's End",'beer'),
 'national_museum_scotland':('National Museum of Scotland','museum'), 'national_gallery_scotland':('National Gallery','art_gallery'),
 'portrait_gallery_scotland':('Scottish National Portrait Gallery','art_gallery'), 'edinburgh_central_library':('Central Library','library'),
 'armstrongs_vintage':('W. Armstrong & Son','clothing_store'), 'black_cat_pub':('The Black Cat','beer'),
 'st_cecilias_hall':("St Cecilia's Hall",'theatre'), 'st_marys_catholic_cathedral':("St Mary's Metropolitan Cathedral (RC)",'place_of_worship'),
 'scottish_parliament':('The Scottish Parliament','information'), 'whiski_rooms':('Whiski Rooms','restaurant'),
 'salisbury_arms':('The Salisbury Arms','beer'), 'old_bell_inn':('Old Bell Inn','beer'), 'the_southern_bar':('The Southern','beer'),
 'greenmantle_rum_bar':('Greenmantle','beer'), 'la_casa_newington':('La Casa','restaurant'), 'hotel':('Dorstan Hotel','lodging')
}
MAX_DIST={'arthur_s_seat':1000,'st_anthony_s_chapel_ruins':600,'holyrood_park':1200,'the_meadows':1000,'princes_street_gardens':350,'calton_hill':300,'duddingston_loch':400,'blackford_hill':450}
# Coverage-specific and not a promise of opening. Select from the current master.
DEFAULT_IDS="""the_bow_bar the_jolly_judge the_guildford_arms cafe_royal worlds_end_pub salisbury_arms old_bell_inn the_southern_bar the_dog_house greenmantle_rum_bar sheep_heid_inn tipsy_midgie_whisky_bar black_cat_pub whiski_rooms holyrood_distillery the_scotch_whisky_experience the_abbey the_booking_office_wetherspoon the_standing_order_wetherspoon snax_cafe_west_register_street snax_cafe_buccleuch_street the_edinburgh_larder_blackfriars_street mums_great_comfort_food newington_cafe black_medicine_coffee_co the_milkman the_original_mosque_kitchen_cafe mosque_kitchen_nicolson nile_valley_cafe la_casa_newington oink_victoria_street makars_mash_bar the_jazz_bar whistle_binkies sandy_bell_s the_royal_oak national_museum_scotland national_gallery_scotland portrait_gallery_scotland museum_of_edinburgh st_cecilias_hall the_writers_museum museum_on_the_mound surgeons_hall_museum edinburgh_castle palace_holyroodhouse st_giles_cathedral greyfriars_kirk canongate_kirk greyfriars_kirkyard old_calton_burial_ground cadenhead_s_whisky_shop royal_mile_whiskies armstrongs_vintage black_moon_botanica_thistle museum_magic_fortune_witchcraft museum_context_victoria the_wyrd_shop princes_street_gardens the_meadows dunbars_close_garden holyrood_park innocent_railway_tunnel calton_hill arthur_s_seat scott_monument dean_village st_bernards_well mary_kings_close camera_obscura scottish_parliament victoria_street""".split()
CATS=[('A','Pubs','#99532d'),('B','Whisky / Destillerien','#885e27'),('C','Frühstück','#ad592e'),('D','Cafés','#896444'),('E','Essen','#9f3f42'),('F','Livemusik','#78539b'),('G','Museen','#365b93'),('H','Historische Bauten','#62606b'),('I','Kirchen','#66527b'),('J','Friedhöfe','#4d6265'),('K','Einkaufen','#167675'),('L','Whimsical','#7c4c89'),('M','Parks / Gärten','#447649'),('N','Natur / Wege','#477948'),('O','Aussicht','#287a81'),('P','Touren / Erlebnisse','#536e8b')]
def cat(p):
 t=p.get('tags',[]); k=p['primary_category']; id=p['id']
 if 'breakfast' in t:return 'C'
 if 'live_music' in t and id in ('the_jazz_bar','whistle_binkies','sandy_bell_s','the_royal_oak','the_voodoo_rooms'):return 'F'
 if k=='whisky_bar' or id in ('holyrood_distillery','the_scotch_whisky_experience','the_edinburgh_gin_distillery_and_bar'):return 'B'
 if 'whimsical' in p.get('categories',[]) and (k=='shop' or id in ('museum_magic_fortune_witchcraft','witches_well','edinburgh_dungeon','the_witchery_by_castle')):return 'L'
 return {'pub':'A','cafe':'D','restaurant':'E','museum':'G','castle':'H','ruin':'H','church':'I','cemetery':'J','shop':'K','park':'M','nature':'N','viewpoint':'O','tour':'P','experience':'P'}[k]
def located(p,named):
 a=world(p['lat'],p['lon']);name,cls=ALIASES.get(p['id'],(p['name'],None))
 options=[]
 for n,pt,c,sub in named.get(norm(name),[]):
  if cls and c!=cls:continue
  if c in ('bus','information','parking') and not cls:continue
  if distance(a,pt)<=MAX_DIST.get(p['id'],230):options.append((distance(a,pt),n,pt,c))
 options.sort(key=lambda t:t[0])
 # A duplicate at the same premises is fine. If two distant same-name venues are
 # comparably close, retain original coordinates and flag as approximate.
 if options and (len(options)==1 or options[1][0]-options[0][0]>45 or distance(options[1][2],options[0][2])<30):
  dis,n,pt,c=options[0];lat,lon=latlon(*pt)
  return dict(lat=round(lat,7),lon=round(lon,7),quality='osm_named_point',matched_name=n,shift_m=round(dis),source='OpenFreeMap / OpenMapTiles / OpenStreetMap, 2026-12-20')
 return dict(lat=p['lat'],lon=p['lon'],quality='source_exact' if p.get('geocode_status')=='exact' else 'approximate',source='POI-Master',matched_name=None)
def inmap(p,c,pad=0):
 x,y=world(p['lat'],p['lon']); X,Y,U,V=c['bounds'];return X+pad<=x<=U-pad and Y+pad<=y<=V-pad
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--download',action='store_true');args=ap.parse_args()
 if args.download:
  TILES.mkdir(exist_ok=True)
  for x in range(8044,8050):
   for y in range(5104,5108):
    f=TILES/f'{x}-{y}.pbf'
    if not f.exists():urllib.request.urlretrieve(SOURCE.format(z=14,x=x,y=y),f)
 if len(list(TILES.glob('*.pbf')))!=24:raise SystemExit('24 local source tiles required; use --download')
 OUT.mkdir(exist_ok=True)
 allfeatures,named=read_data();print('features',len(allfeatures),flush=True)
 configs=[map_config(s) for s in SPECS]
 for c in configs:generate(c,allfeatures)
 master=json.loads((ROOT/'data/edinburgh_master_v1_2.json').read_text())
 dest=ROOT/'data/print-guide.json';old=json.loads(dest.read_text()) if dest.exists() else {}
 registry=old.get('registry',{});counter=collections.Counter()
 for code in registry.values():counter[code[0]]=max(counter[code[0]],int(code[1:]))
 positions={};eligible=[]
 for p in master['pois']:
  if p['id'] not in registry:
   l=cat(p);counter[l]+=1;registry[p['id']]=l+str(counter[l])
  pos=located(p,named);positions[p['id']]=pos
  if any(inmap(pos,c) for c in configs):eligible.append(p['id'])
 hotel=located(dict(id='hotel',**master['meta']['hotel_reference']),named)
 defaults=[i for i in DEFAULT_IDS if i in eligible and next(p for p in master['pois'] if p['id']==i).get('trip_availability')!='closed_for_trip']
 print('eligible',len(eligible),'default',len(defaults),'default approximate',sum(positions[i]['quality']=='approximate' for i in defaults),'hotel',hotel)
 print('default excluded',set(DEFAULT_IDS)-set(defaults))
 cfg=dict(version='1.0',source_date='2026-12-20',source_url=SOURCE,source_attribution='© OpenStreetMap contributors · OpenMapTiles · OpenFreeMap; Daten ODbL · openstreetmap.org/copyright',categories=[dict(letter=a,label=b,color=c) for a,b,c in CATS],maps=configs,registry=registry,positions=positions,hotel=hotel,default_ids=defaults,max_selection=80)
 dest.write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
