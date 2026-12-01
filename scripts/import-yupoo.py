import concurrent.futures,hashlib,html,json,os,re,time,urllib.request,urllib.parse
from html.parser import HTMLParser
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT=os.environ.get('YUPOO_OUTPUT',os.path.join(ROOT,'..','work','findanything-pages','data'))
CACHE=os.path.join(ROOT,'..','work','yupoo-cache')
os.makedirs(OUT,exist_ok=True)
class Gallery(HTMLParser):
 def __init__(self,base):
  super().__init__();self.base=base;self.items=[];self.item=None;self.pages=1
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='a' and 'album__main' in a.get('class','') and re.match(r'/albums/\d+',a.get('href','')):
   self.item={'url':urllib.parse.urljoin(self.base,a['href']).split('?')[0]+'?uid=1','title':a.get('title','')}
  if tag=='img' and self.item and a.get('src','').startswith('https://photo.yupoo.com/'):
   self.item['image']=a['src']
  if tag=='input' and a.get('name')=='page':self.pages=max(self.pages,int(a.get('max','1')))
 def handle_endtag(self,tag):
  if tag=='a' and self.item:
   if self.item.get('title') and self.item.get('image'):self.items.append(self.item)
   self.item=None
def fetch(url):
 request=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
 with urllib.request.urlopen(request,timeout=20) as r:return r.read().decode('utf8')
stores=json.load(open(os.environ.get('YUPOO_STORES',os.path.join(ROOT,'data','stores.json'))))
sellers={}
for s in stores:
 host=urllib.parse.urlsplit(s['url']).hostname
 if host and host!='x.yupoo.com' and host.endswith('.yupoo.com'):sellers.setdefault(host,s)
def crawl(pair):
 host,s=pair;key=hashlib.sha256(host.encode()).hexdigest()[:16];file=os.path.join(OUT,'yupoo-'+key+'.json');info=dict(name=s['name'],host=host,key=key,brands=s['brands'],pages=0,totalPages=None,count=0,status='pending')
 if os.path.exists(file):
  old=json.load(open(file));info.update(old['seller']);items=old['items']
 else:items=[]
 if info['status'] in ['complete','unavailable','paused']:return info
 for item in items:
  parsed=urllib.parse.urlsplit(item['url'])
  item['url']=urllib.parse.urlunsplit((parsed.scheme,parsed.netloc,parsed.path,'uid=1',''))
 page=info['pages']+1
 try:
  seed=os.path.join(CACHE,host+'-'+str(page)+'.html')
  text=open(seed).read() if os.path.exists(seed) else fetch('https://'+host+'/albums?tab=gallery&page='+str(page))
  g=Gallery('https://'+host);g.feed(text)
  if not g.items:raise ValueError('No public album cards returned')
  seen={x['url'] for x in items}
  for x in g.items:
   if x['url'] in seen:continue
   x.update(id=x['url'],source='Yupoo',category='Photo album',origin=s['name'],seller=host,description='Product album from '+s['name']+'.',evidenceUrl=s['url'],tags=[],price=None)
   m=re.search(r'[￥¥]\s*(\d+(?:\.\d+)?)',x['title'])
   if m:x.update(price=float(m[1]),currency='CNY')
   items.append(x);seen.add(x['url'])
  info.pop('error',None);info['failures']=0
  info.update(pages=page,totalPages=g.pages,count=len(items),status='complete' if page>=g.pages else 'importing')
 except Exception as e:
  info['failures']=info.get('failures',0)+1
  info.update(status='unavailable' if not items else 'paused' if info['failures']>=3 else 'importing',error=str(e)[:120])
 tmp=file+'.tmp';json.dump({'seller':info,'items':items},open(tmp,'w'),ensure_ascii=False);os.replace(tmp,file)
 return info
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
 result=list(pool.map(crawl,sellers.items()))
json.dump(result,open(os.path.join(OUT,'yupoo-sellers.json'),'w'),ensure_ascii=False)
print(json.dumps(dict(sellers=len(result),albums=sum(s['count'] for s in result),complete=sum(s['status']=='complete' for s in result),unavailable=sum(s['status']=='unavailable' for s in result),pagesRemaining=sum(max(0,(s['totalPages'] or 0)-s['pages']) for s in result))),flush=True)

