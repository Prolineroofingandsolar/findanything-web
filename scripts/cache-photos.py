import concurrent.futures,hashlib,io,json,os,urllib.parse,urllib.request
from PIL import Image,ImageOps
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));data=os.path.join(root,'data');out=os.path.join(root,'photos');os.makedirs(out,exist_ok=True)
indexfile=os.path.join(data,'photo-cache.json')
index=json.load(open(indexfile)) if os.path.exists(indexfile) else {}
index={url:path for url,path in index.items() if path.startswith('photos/') and os.path.isfile(os.path.join(root,path))}
limit=int(os.environ.get('PHOTO_LIMIT','1200'))
sellers=json.load(open(os.path.join(data,'yupoo-sellers.json')))
if os.environ.get('SELLER_FILTER'):sellers=[s for s in sellers if s['host']==os.environ['SELLER_FILTER']]
groups=[json.load(open(os.path.join(data,'yupoo-'+s['key']+'.json')))['items'] for s in sellers]
candidates=[]
for offset in range(120):
 for group in groups:
  if offset<len(group) and group[offset].get('image') not in index:candidates.append(group[offset])
selected={x['image']:x for x in candidates}
def cache(pair):
 image,item=pair
 try:
  host=urllib.parse.urlsplit(image).hostname
  if host!='photo.yupoo.com':return None
  req=urllib.request.Request(image,headers={'User-Agent':'Mozilla/5.0','Referer':'https://'+item['seller']+'/'})
  with urllib.request.urlopen(req,timeout=15) as r:
   raw=r.read(8*1024*1024+1)
  if len(raw)>8*1024*1024:return None
  picture=Image.open(io.BytesIO(raw));picture=ImageOps.exif_transpose(picture).convert('RGB');picture.thumbnail((420,420))
  name=hashlib.sha256(image.encode()).hexdigest()[:24]+'.webp';picture.save(os.path.join(out,name),'WEBP',quality=73)
  return image,'photos/'+name
 except Exception:return None
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
 for result in pool.map(cache,list(selected.items())[:limit]):
  if result:index[result[0]]=result[1]
tmp=indexfile+'.tmp';json.dump(index,open(tmp,'w'));os.replace(tmp,indexfile);print('Cached photos',len(index),flush=True)
