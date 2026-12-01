import concurrent.futures,html,json,os,re,time,urllib.parse,urllib.request
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));data=os.path.join(root,'data')
file=os.path.join(data,'album-details.json');details=json.load(open(file)) if os.path.exists(file) else {}
sellers=json.load(open(os.path.join(data,'yupoo-sellers.json')))
if os.environ.get('SELLER_FILTER'):sellers=[s for s in sellers if s['host']==os.environ['SELLER_FILTER']]
groups=[json.load(open(os.path.join(data,'yupoo-'+s['key']+'.json')))['items'] for s in sellers]
todo=[]
for i in range(20):
 for g in groups:
  if len(g)>i and g[i]['url'].split('?')[0] not in details:todo.append(g[i])
def fetch(item):
 url=item['url'].split('?')[0]+'?uid=1'
 try:
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=15) as r:text=html.unescape(r.read(4*1024*1024).decode())
  if 'showalbum' not in text:return None
  links=[]
  for raw in re.findall(r'https?://[^\s<>"\x27]+',text):
   raw=raw.split(chr(92))[0].rstrip('.,;)');u=urllib.parse.urlsplit(raw);host=u.hostname or ''
   source='Weidian' if (host=='weidian.com' or host.endswith('.weidian.com')) and re.search(r'(?:\?|&)itemID=\d+',raw) else 'Taobao' if (host=='taobao.com' or host.endswith('.taobao.com')) and re.search(r'(?:\?|&)id=\d+',raw) else '1688' if (host=='1688.com' or host.endswith('.1688.com')) and re.search(r'/offer/\d+',raw) else None
   if source and raw not in [x['url'] for x in links]:links.append({'url':raw,'source':source})
  return item['url'].split('?')[0],dict(links=links,checkedAt=time.time(),title=item['title'],image=item['image'],seller=item['seller'],origin=item['origin'],price=item.get('price'),currency=item.get('currency'))
 except Exception:return None
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
 for result in pool.map(fetch,todo[:int(os.environ.get('DETAIL_LIMIT','120'))]):
  if result:details[result[0]]=result[1]
tmp=file+'.tmp';json.dump(details,open(tmp,'w'),ensure_ascii=False);os.replace(tmp,file)
items={}
for album,info in details.items():
 for link in info['links']:
  items.setdefault(link['url'],dict(id=link['url'],url=link['url'],source=link['source'],title=info['title'],image=info['image'],origin=info['origin'],seller=info['seller'],category='Product listing',price=None,tags=[],description='Buying link found on the seller album.',evidenceUrl=album+'?uid=1',checkedAt=info['checkedAt']))
json.dump(list(items.values()),open(os.path.join(data,'marketplace-finds.json'),'w'),ensure_ascii=False)
print('Checked albums',len(details),'Direct marketplace listings',len(items),flush=True)
