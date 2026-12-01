import collections,gzip,json,os,re,unicodedata
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));data=os.path.join(root,'data')
sellers=json.load(open(os.path.join(data,'yupoo-sellers.json')))
prefixes=collections.defaultdict(lambda:collections.defaultdict(list));sample=[]
aliases={'trainers':'shoe','trainer':'shoe','sneakers':'shoe','sneaker':'shoe','shoes':'shoe','grey':'gray','hoody':'hoodie','trousers':'pants'}
for seller in sellers:
 items=json.load(open(os.path.join(data,'yupoo-'+seller['key']+'.json')))['items']
 sample.extend(items[:2])
 for i,item in enumerate(items):
  text=unicodedata.normalize('NFKD',' '.join([item['title'],item['origin']]).lower())
  text=re.sub(r'\b(nb|new\s*balance)\b','new balance',text)
  text=re.sub(r'\bnb(?=\d)','new balance ',text)
  text=re.sub(r'\b(lp|loro\s*piana)\b','loro piana',text)
  words=set(re.findall(r'[a-z]+|\d+|[\u4e00-\u9fff]',text))
  for word in words:
   word=aliases.get(word,word[:-1] if word.endswith('s') else word)
   if word:prefixes[word[:2]][word].append(seller['key']+':'+str(i))
os.makedirs(os.path.join(data,'search'),exist_ok=True)
for prefix,terms in prefixes.items():
 with gzip.open(os.path.join(data,'search',prefix.encode().hex()+'.json.gz'),'wt',encoding='utf8') as f:json.dump(terms,f,ensure_ascii=False,separators=(',',':'))
json.dump(sample[:96],open(os.path.join(data,'yupoo-search.json'),'w'),ensure_ascii=False,separators=(',',':'))
print('Search index built for',sum(s['count'] for s in sellers),'product albums')
