"""Resolve supported product URLs and cache public prices without guessing."""
import concurrent.futures,html,json,os,re,time,urllib.error,urllib.parse,urllib.request
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA=os.environ.get('PURCHASE_DATA',os.path.join(ROOT,'data'))
def target(raw):
 try:
  u=urllib.parse.urlsplit(html.unescape(raw).rstrip('.,;)'));h=u.hostname or '';q=urllib.parse.parse_qs(u.query)
  if u.scheme not in ('http','https'):return None
  if (h=='weidian.com' or h.endswith('.weidian.com')) and re.fullmatch(r'\d+',q.get('itemID',[''])[0]):return {'url':'https://weidian.com/item.html?itemID='+q['itemID'][0],'source':'Weidian'}
  for domain,source,host in [('taobao.com','Taobao','item.taobao.com'),('tmall.com','Tmall','detail.tmall.com')]:
   if (h==domain or h.endswith('.'+domain)) and re.fullmatch(r'\d+',q.get('id',[''])[0]):return {'url':'https://'+host+'/item.htm?id='+q['id'][0],'source':source}
  if (h=='1688.com' or h.endswith('.1688.com')) and (m:=re.fullmatch(r'/offer/(\d+)\.html',u.path)):return {'url':'https://detail.1688.com/offer/'+m[1]+'.html','source':'1688'}
 except Exception:pass
 return None

def parse_price(text,source):
 text=html.unescape(text)
 if source=='Weidian':
  match=re.search(r'<span[^>]*class=["\x27]cur-price["\x27][^>]*>\s*(\d+(?:\.\d+)?)',text)
  if match:return float(match[1])
 # Only a product's explicit structured offer / product price metadata, never arbitrary numbers.
 for pattern in [r'<meta[^>]+(?:property|itemprop)=["\x27](?:product:price:amount|price)["\x27][^>]+content=["\x27](\d+(?:\.\d+)?)',r'"@type"\s*:\s*"Offer"[^{}]{0,1500}?"price"\s*:\s*"?(\d+(?:\.\d+)?)']:
  if m:=re.search(pattern,text,re.I):return float(m[1])
 return None

def load(name,default):
 p=os.path.join(DATA,name);return json.load(open(p)) if os.path.exists(p) else default

def save(name,value):
 path=os.path.join(DATA,name)
 with open(path+'.tmp','w') as f:json.dump(value,f,ensure_ascii=False)
 os.replace(path+'.tmp',path)

def run():
 details=load('album-details.json',{});finds=load('marketplace-finds.json',[]);catalog=load('community-catalog.json',[]);cache=load('purchase-prices.json',{})
 # Group direct product records by their exact source post, avoiding unrelated thread comments.
 by_evidence={};albums_by_evidence={}
 for row in catalog:
  if row.get('source')=='Yupoo':albums_by_evidence.setdefault(row.get('evidenceUrl'),[]).append(row['url'])
  if t:=target(row.get('url','')):by_evidence.setdefault(row.get('evidenceUrl'),[]).append({**t,'title':row['title']})
 for row in catalog:
  if row.get('source')=='Reddit':
   row['buyLinks']=by_evidence.get(row['url'],row.get('buyLinks',[]));row['albumUrls']=albums_by_evidence.get(row['url'],row.get('albumUrls',[]))
 urls={}
 for info in details.values():
  info['links']=[{**link,**t} for link in info.get('links',[]) if (t:=target(link['url']))]
  for link in info['links']:urls[link['url']]=link
 for row in finds+catalog:
  for link in [row]+row.get('buyLinks',[]):
   if t:=target(link.get('url','')):urls[t['url']]=t
 priority={t['url'] for row in catalog for link in [row]+row.get('buyLinks',[]) if (t:=target(link.get('url','')))}
 now=time.time();todo=[t for u,t in urls.items() if 'availability' not in cache.get(u,{}) or now-cache.get(u,{}).get('attemptedAt',0)>86400]
 todo.sort(key=lambda t:t['url'] not in priority)
 def fetch_price(t):
  result={'attemptedAt':now,'availability':'unknown'};u=t['url']
  try:
   request=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'})
   with urllib.request.urlopen(request,timeout=15) as r:
    if (target(r.url) or {}).get('url')!=u:return u,{**cache.get(u,{}),**result}
    text=r.read(4*1024*1024).decode('utf-8','replace')
   price=parse_price(text,t['source'])
   if price and 0<price<1000000:result.update(price=price,currency='CNY',priceCheckedAt=now*1000,priceSource=u,availability='reachable')
  except urllib.error.HTTPError as error:
   if error.code in (404,410):result['availability']='unavailable'
  except (OSError, ValueError):pass
  # Retain the previous known price, with its original checked date, on failure.
  return u,{**cache.get(u,{}),**result}
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
  for future in concurrent.futures.as_completed([pool.submit(fetch_price,t) for t in todo[:int(os.environ.get('PRICE_LIMIT','100'))]]):
   u,info=future.result();cache[u]=info

 def enrich(row):
  t=target(row.get('url',''));known=cache.get(t['url'],{}) if t else {}
  if known.get('price'):row.update({k:v for k,v in known.items() if k!='attemptedAt'})
 for row in finds+catalog:enrich(row)
 for name,obj in [('album-details.json',details),('marketplace-finds.json',finds),('community-catalog.json',catalog),('purchase-prices.json',cache)]:
  save(name,obj)
 print('Purchase URLs',len(urls),'prices available',sum(bool(v.get('price')) for v in cache.values()),'checked this pass',min(len(todo),int(os.environ.get('PRICE_LIMIT','100'))),flush=True)
if __name__=='__main__':run()
