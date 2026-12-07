import fitz,re,json,collections,sys,pathlib
P=fitz.open(sys.argv[1]); OUT=pathlib.Path(__file__).resolve().parents[1]; foods={}; issues=[]
C=re.compile(r'\d{2}_\d{4}$'); NUM=re.compile(r'\[?\(?-?(?:\d+(?:[.,]\d+)?|\.\d+)\)?\]?$|(?i:tr)')
xc=lambda w:(w[0]+w[2])/2
yc=lambda w:(w[1]+w[3])/2
PKEY='edible_portion energy water_g protein_g fat_g carb_g fibre_g ash_g'.split(); MKEY='calcium_mg iron_mg magnesium_mg phosphorus_mg potassium_mg sodium_mg zinc_mg copper_mg'.split(); VKEY='vitamin_a_mcg retinol_mcg beta_carotene_mcg vitamin_d_mcg vitamin_e_mg thiamin_mg riboflavin_mg niacin_mg vitamin_b6_mg folate_mcg vitamin_c_mg'.split()
GROUPS=['Cereals and their products','Pulses, legumes and their products','Vegetables and their products','Leafy vegetables','Starchy roots, tubers and their products','Nuts, seeds and their products','Spices, condiments and herbs','Fruits','Fish, shellfish and their products','Meat, poultry and their products','Eggs and their products','Milk and its products','Fat and oils','Beverages','Miscellaneous']
def put(f,k,t,page,annex=False):
 d=f['annex'] if annex else f['nutrients']; flag='missing' if not t else 'trace' if t.lower()=='tr' else 'bracketed' if '[' in t else 'reported'; value=None
 if t and flag!='trace':
  try: value=float(t.strip('[]()').replace(',','.'))
  except: issues.append([page,f['code'],k,t]);flag='unparsed'
 if k in d and d[k]['raw']!=t: issues.append([page,f['code'],k,'duplicate',d[k]['raw'],t]);return
 d[k]={'value':value,'status':flag,'raw':t,'pdf_page':page}
def getfood(code):
 return foods.setdefault(code,{'code':code,'category':GROUPS[int(code[:2])-1],'nutrients':{},'annex':{},'source_pages':[]})
def textwords(ws):
 return ' '.join(w[4] for w in sorted(ws,key=lambda a:(round(yc(a)/4),a[0])))
def getcells(ws,code,centers,low,high,page):
 cells=[[] for _ in centers]; cy=yc(code)
 for w in ws:
  if w[0]<low or w[0]>high or not NUM.fullmatch(w[4]) or abs(yc(w)-cy)>5 or abs((w[3]-w[1])-(code[3]-code[1]))>1.7: continue
  j=min(range(len(centers)),key=lambda j:abs(xc(w)-centers[j]));cells[j].append(w)
 return [' '.join(w[4] for w in sorted(c,key=lambda w:w[0])) for c in cells]
for page in range(28,161):
 ws=P[page-1].get_text('words'); codes=sorted([w for w in ws if C.fullmatch(w[4])],key=yc); heads=sorted([w for w in ws if w[4]=='Code' and w[0]<130],key=yc)
 for hi,h in enumerate(heads):
  y=yc(h); end=yc(heads[hi+1])-18 if hi+1<len(heads) else 535; header=[w for w in ws if abs(yc(w)-y)<20 and w[0]>h[2]]; words={w[4] for w in header}; typ='P' if 'Energy' in words else 'V' if 'Retinol' in words else 'M' if 'Ca' in words else None
  if not typ: print('UNKNOWN',page,words);continue
  if typ=='P':
   keys=PKEY; centers=[]
   for label in ['coefficient','Energy','Water','Protein','Fat','Carbohydrate','fibre','Ash']:
    a=[w for w in header if w[4]==label]; centers.append(xc(a[0]))
   # energy midpoint, fibre header may be left aligned before (g)
   units=[w for w in header if w[4]=='(g)'];
   for j in range(2,8):
    if units:
     a=min(units,key=lambda w:abs(xc(w)-centers[j]));
     if abs(xc(a)-centers[j])<14 and j!=5: centers[j]=(centers[j]+xc(a))/2
   beng=[w for w in header if w[4]=='Bengali']; bnstart=beng[0][0] if beng else 280
   # start column from actual header Food preceding Bengali
   fs=[w for w in header if w[4]=='Food']; bnstart=sorted(fs,key=xc)[-1][0]-4
   low=(centers[0]+centers[1])/2- (centers[1]-centers[0]);
  elif typ=='M':
   keys=MKEY; labs=['Ca','Fe','Mg','P','K','Na','Zn','Cu']; centers=[]
   for l in labs:
    a=next(w for w in header if w[4]==l); u=min([w for w in header if w[4]=='(mg)'],key=lambda w:abs(xc(w)-xc(a)));centers.append((a[0]+u[2])/2)
   low=centers[0]-(centers[1]-centers[0])/2
  else:
   keys=VKEY; units=sorted([w for w in header if w[4] in ('(mg)','(mcg)')],key=xc);centers=list(map(xc,units));low=centers[0]-(centers[1]-centers[0])/2
  if len(centers)!=len(keys): print('BAD HEADER',page,typ,centers);continue
  sub=[c for c in codes if y+(8 if page==154 and typ=='M' else 14)<yc(c)<end]
  for ci,c in enumerate(sub):
   f=getfood(c[4]); f['source_pages'].append(page); vals=getcells(ws,c,centers,low,800,page)
   if typ=='P':
    # use main-size text near row; avoid neighboring main rows
    cy=yc(c); lo=max(y+15,cy-14,(yc(sub[ci-1])+cy)/2 if ci else 0); hi2=min(end,cy+14,(yc(sub[ci+1])+cy)/2 if ci+1<len(sub) else 999)
    names=[w for w in ws if lo<yc(w)<hi2 and w[0]>c[2]+3 and w[0]<low and abs((w[3]-w[1])-(c[3]-c[1]))<1.5]
    f['english']=textwords([w for w in names if w[0]<bnstart]); f['bengali_roman']=textwords([w for w in names if w[0]>=bnstart]); f['table_page']=page-25
   for k,t in zip(keys,vals):
    if k=='energy':
     parts=t.split();
     if len(parts)==2:
      put(f,'energy_kcal',parts[0],page);put(f,'energy_kj',parts[1],page)
      if float(parts[0].strip('()'))>float(parts[1].strip('()')): issues.append([page,c[4],'energy_order_check',t])
     else: issues.append([page,c[4],'energy',t]);put(f,'energy_kcal','',page);put(f,'energy_kj','',page)
    else: put(f,k,t,page)
# Annex column definitions (from printed headers, not inferred nutrient values)
A={165:('protein_g ILE LEU LYS MET CYS PHE TYR THR TRP VAL ARG HIS ALA ASP GLU GLY PRO SER',[206,236,267,298,329,359,390,421,452,482,513,544,575,605,636,667,698,729,760]),168:('water_g fat_g FASAT FAMS FAPU F14D0 F15D0 F16D0 F17D0 F18D0 F20D0 F22D0 F24D0',[223,267,311,355,400,444,488,532,577,621,665,710,753]),169:('F16D1 F16D1CN7 F18D1 F18D1N9 F18D1CN7 F20D1CN11 F20D1CN9 F22D1CN9 F24D1CN9 F18D2 F18D2CN6 F18D3 F18D3CN3 F20D4N6',[222,263,304,345,386,427,468,509,550,591,632,673,714,755]),171:('F14D1 F16D1 F16D1CN7 F18D1 F18D1N9 F20D1 F20D1CN11 F20D1CN9 F22D1 F22D1CN9',[276,328,381,433,486,539,591,644,696,749]),172:('F18D2 F18D2CN6 F20D2 F20D3 F18D3CN3 F18D3N6 F20D3N6 F18D4 F20D4 F20D4N6 F20D5CN3 F22D5CN3 F22D6CN3',[317,354,391,427,464,501,538,574,611,648,684,721,757]),173:('water_g fat_g FASAT FAMS FAPU CHOL F4D0 F6D0 F8D0 F10D0 F12D0 F14D0 F15D0 F16D0 F18D0 F20D0',[279,310,341,372,403,434,465,499,533,565,597,629,660,692,724,758]),174:('water_g fat_g FASAT FAMS FAPU CHOL F4D0 F6D0 F8D0 F10D0 F12D0 F14D0 F16D0 F17D0 F18D0 F20D0 F22D0 F24D0',[197,228,261,294,327,361,395,428,461,494,526,559,594,629,662,694,727,760]),176:('water_g TPC DPPH ORAC',[390,447,546,666]),178:('water_g PHYTAC OXALAC',[457,577,674]),181:('water_g SUGAR',[550,671])}
# inspect additional headers before enabling continuation pages
for page in [166,167,170,177,179,180,182]: A[page]=A[{166:165,167:165,170:169,177:176,179:178,180:178,182:181}[page]]
# Multi-table pages and continuation fragments: segment by vertical coordinate.
segments=[]
for page,(ks,centers) in A.items():
 end={170:115,173:280,174:340}.get(page,999)
 segments.append((page,ks,centers,0,end))
segments.extend([
 (170,'water_g fat_g FASAT FAMS FAPU CHOL F14D0 F15D0 F16D0 F17D0 F18D0 F20D0 F22D0 F24D0',[308,343,377,412,446,481,515,549,584,620,655,690,724,758],170,999),
 (173,'F14D1CN5 F16D1CN7 F18D1N9 F20D1CN9 F22D1CN9 F18D2CN6 F20D2 F18D3CN3 F18D3N6',[371,416,461,510,562,610,655,704,752],340,999),
 (174,'F16D1 F16D1CN7 F18D1 F18D1N9 F18D1CN7 F20D1 F20D1CN9 F22D1CN9 F24D1CN9 F18D2 F18D2CN6 F18D3 F18D3CN3 F20D4 F20D4N6 F22D6CN3',[218,253,286,324,360,394,430,468,505,543,581,617,651,685,720,757],400,999),
 (175,'F16D1 F16D1CN7 F18D1 F18D1N9 F18D1CN7 F20D1 F20D1CN9 F22D1CN9 F24D1CN9 F18D2 F18D2CN6 F18D3 F18D3CN3 F20D4 F20D4N6 F22D6CN3',[218,253,286,324,360,394,430,468,505,543,581,617,651,685,720,757],0,85),
 (175,'water_g TPC DPPH ORAC',[390,447,546,666],140,999),
])
for page,ks,centers,lo,hi in segments:
 ws=P[page-1].get_text('words'); codes=[w for w in ws if C.fullmatch(w[4]) and lo<yc(w)<hi]; keys=ks.split();low=centers[0]-(centers[1]-centers[0])/2
 for c in codes:
  if c[4] not in foods: issues.append([page,c[4],'unknown annex food']);continue
  f=foods[c[4]]; vals=getcells(ws,c,centers,low,800,page)
  for k,t in zip(keys,vals):
   if k in ('water_g','fat_g','protein_g'):continue
   if t: put(f,k,t,page,True)
# Add missing keys explicitly, flag source alternative definitions separately
for f in foods.values():
 for k in PKEY[:1]+['energy_kcal','energy_kj']+PKEY[2:]+MKEY+VKEY:
  if k not in f['nutrients']: f['nutrients'][k]={'value':None,'status':'unextracted','raw':'','pdf_page':None};issues.append([None,f['code'],k,'unextracted'])
 for k,alt in [('fibre_g','FIBC'),('beta_carotene_mcg','CARTB'),('vitamin_e_mg','TOCPHA'),('niacin_mg','NIA')]:
  v=f['nutrients'][k];
  if v['status']=='bracketed': v['alternative_tag']=alt
 f['recipe_calculated']='*' in f.get('english','')
 f['source_pages']=sorted(set(f['source_pages']))
foods=sorted(foods.values(),key=lambda f:f['code']); (OUT/'data'/'fct-2013.json').write_text(json.dumps(foods,ensure_ascii=False,indent=2));(OUT/'reports'/'extraction-issues.json').write_text(json.dumps(issues,ensure_ascii=False,indent=2));print('foods',len(foods),'groups',collections.Counter(f['code'][:2] for f in foods),'issues',len(issues)); print(collections.Counter(x[2] for x in issues));print('counts',{k:sum(f['nutrients'][k]['value'] is not None for f in foods) for k in foods[0]['nutrients']});print('annex',collections.Counter(k for f in foods for k,v in f['annex'].items() if v['value'] is not None))
