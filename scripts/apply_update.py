#!/usr/bin/env python3
"""Patch existing v6 JS without changing its layout. Run with Python 3.9+."""
import argparse,json,pathlib,re,csv,collections,subprocess,shutil,hashlib,urllib.request
ROOT=pathlib.Path(__file__).resolve().parents[1]
DATA=json.loads((ROOT/'data/fct-2013.json').read_text(encoding='utf-8'))
BN={'02_0015':'মসুর ডাল, সিদ্ধ, লবণ ছাড়া','01_0037':'ভাত, BR-28, সিদ্ধ, লবণ ছাড়া','01_0038':'ভাত, ঢেঁকিছাঁটা বাদামি চাল, সিদ্ধ, লবণ ছাড়া','01_0039':'ভাত, বাদামি চাল, সিদ্ধ, লবণ ছাড়া','01_0040':'ভাত, সুগন্ধি আতপ চাল, সিদ্ধ, লবণ ছাড়া','01_0041':'ভাত, আতপ চাল, সিদ্ধ, লবণ ছাড়া','03_0001':'ডাঁটা, কাঁচা','03_0048':'করলা ভাজি'}
ALT={'fibre_g':'crude_fibre_g','beta_carotene_mcg':'beta_carotene_only_mcg','vitamin_e_mg':'alpha_tocopherol_mg','niacin_mg':'niacin_only_mg'}
def merge(old):
 by={x['code']:x for x in old}; assert len(by)==len(old)==381,'Expected 381 unique v6 rows'
 assert set(by)=={x['code'] for x in DATA},'Food code mismatch; aborting.'
 rows=[]; changes=[]
 for f in DATA:
  code=f['code']; o=by[code]; n=dict(o)
  n.update(english=f['english'],english_source=f['english'],english_name=f['english'],name_en=f['english'],bengali_roman=f['bengali_roman'] or o.get('bengali_roman',''),source_pages=f['source_pages'],table_page=f['table_page'],recipe_calculated=f['recipe_calculated'],source_id='BD_FCT_2013',nutrient_metadata=f['nutrients'],annex=f['annex'])
  if code in BN:
   for k in ('bengali','bangla_name','name_bn'): n[k]=BN[code]
  for k,v in f['nutrients'].items():
   value=v['value']; oldval=o.get(k)
   if oldval!=value: changes.append([code,k,oldval,value,v['status'],v['pdf_page'],v['raw']])
   n[k]=value
   if k in ALT:
    n[ALT[k]]=None
    if v.get('alternative_tag'): n[ALT[k]]=value;n[k]=None
  rows.append(n)
 return rows,changes

def replace_once(s,pattern,repl,label):
 s2,n=re.subn(pattern,lambda m:repl(m),s,count=1,flags=re.S)
 if n!=1: raise ValueError(f'Expected v6 structure not found: {label}; no output written')
 return s2

def apply(s):
 m=re.search(r'const FOODS\s*=\s*(\[.*?\]);',s,re.S)
 if not m: raise ValueError('FOODS array missing')
 old=json.loads(m[1]);new,changes=merge(old)
 s=s[:m.start(1)]+json.dumps(new,ensure_ascii=False,separators=(',',':'))+s[m.end(1):]
 # Correct display names while retaining other curated Bengali aliases.
 s=replace_once(s,r'function nameEn\(f\)\s*\{.*?\n\}',lambda m:'function nameEn(f){return f?.name_en||f?.english||"";}','nameEn')
 s=replace_once(s,r'function nameBn\(f\)\s*\{.*?\n\}',lambda m:'function nameBn(f){const fixes='+json.dumps(BN,ensure_ascii=False)+';const x=CANONICAL_NAMES[f?.code];return fixes[f?.code]||(x&&x.bn)||f?.name_bn||f?.bengali||f?.name_en||f?.code||"খাবার";}','nameBn')
 # Keep the existing key schema; label FCT definitions accurately.
 for a,b in [('"কার্বোহাইড্রেট","g"','"Available carbohydrate","g"'),('"বিটা-ক্যারোটিন","µg"','"Beta-carotene equivalents","µg"'),('"নায়াসিন","mg"','"Niacin equivalents","mg"'),('"ভিটামিন E","mg"','"Vitamin E (α-TE)","mg"'),('"Vitamin A","µg"','"Vitamin A (RAE)","µg"')]:s=s.replace(a,b)
 # Null means incomplete, never a known zero or complete total.
 s=replace_once(s,r'function plateTotals\(\)\s*\{.*?\n\}',lambda m:'''function plateTotals(){
 const t={}; NUTRIENTS.forEach(m=>{const k=m[0];let sum=0,complete=plate.length>0;for(const x of plate){const f=FOODS.find(z=>z.code===x.code);const v=gramsValue(f?.[k],x.grams);if(v===null){complete=false;}else{sum+=v;}}t[k]=complete?sum:null;});return t;
}''','plateTotals')
 s=replace_once(s,r'function plateCheckHTML\(t\)\s*\{',lambda m:m[0]+ '\n if(Object.values(t).some(v=>v===null))return `<p class="bd-note">Incomplete nutrient coverage: missing/trace/alternative-method values are not treated as zero. Clinical summary withheld.</p>`;','plateCheckHTML')
 # Explicit provenance in the nutrient details; do not substitute alternate values into primary fields.
 s=replace_once(s,r'function nutritionTab\(f\)\s*\{.*?\n\}',lambda m:'''function nutritionTab(f){
 const md=f.nutrient_metadata||{}, a=f.annex||{};
 const render=(k,v,unit)=>`<div><span>${esc(k)}</span><b>${v.status==="trace"?"Tr":v.status==="missing"?"—":esc(v.raw)}</b><small>${esc(unit)} · PDF p.${v.pdf_page??"—"}${v.alternative_tag?" · "+esc(v.alternative_tag):v.status==="bracketed"?" · quality flag":""}</small></div>`;
 const primary=NUTRIENTS.map(m=>render(m[1],md[m[0]]||{status:"missing",raw:"",pdf_page:null},m[2]+"/100g")).join("");
 const annex=Object.entries(a).map(([k,v])=>render(k,v,k==="SUGAR"||/^F/.test(k)?"g/100g":k==="TPC"?"mg GAE/100g":k==="DPPH"||k==="ORAC"?"µmol TE/100g":"mg/100g")).join("");
 return `<p class="bd-note">Source: FCT Bangladesh 2013 · 100 g edible portion. Tr = trace; — = missing; [ ] = alternative method or low quality. Recipe-calculated: ${f.recipe_calculated?"yes":"no"}. Crude fibre is not dietary fibre.</p><div class="bd-fullnut">${primary}</div>${annex?`<h3>FCT annex components</h3><div class="bd-fullnut">${annex}</div>`:""}`;
}''','nutritionTab')
 s=s.replace('Bangladesh Food Composition Database Pro v6','Bangladesh Food Composition Database Pro v7 (FCT source audit)')
 return s,changes,old,new

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=pathlib.Path,default=pathlib.Path.cwd());p.add_argument('--download',action='store_true',help='Download existing v6 JS from public GitHub if missing');p.add_argument('--write',action='store_true',help='Replace repo JS after validation; otherwise stage output only');args=p.parse_args()
 source=args.repo/'bangladesh-food-composition-blogger.js'
 if source.exists():raw=source.read_bytes()
 elif args.download:raw=urllib.request.urlopen('https://raw.githubusercontent.com/probalsarpv-byte/bangladesh-food-composition-blogger/main/bangladesh-food-composition-blogger.js',timeout=30).read()
 else:raise SystemExit('Existing JS missing. Use --repo PATH or --download.')
 s=raw.decode('utf-8-sig'); updated,changes,old,new=apply(s)
 stage=ROOT/'generated';stage.mkdir(exist_ok=True); target=stage/source.name;target.write_text(updated,encoding='utf-8')
 if shutil.which('node'):subprocess.run(['node','--check',str(target)],check=True)
 with (stage/'cell-diff.csv').open('w',encoding='utf-8-sig',newline='') as fp:
  w=csv.writer(fp);w.writerow(['food_code','field','old_value','fct_value','status','pdf_page','raw']);w.writerows(changes)
 (stage/'merge-summary.json').write_text(json.dumps({'input_sha256':hashlib.sha256(raw).hexdigest(),'foods':len(new),'changed_source_cells':len(changes),'added_numeric':sum(r[2] is None and r[3] is not None for r in changes),'removed_numeric':sum(r[2] is not None and r[3] is None for r in changes),'different_numeric':sum(r[2] is not None and r[3] is not None for r in changes)},indent=2))
 if args.write:
  if source.exists():shutil.copy2(source,stage/'original-v6.js.bak')
  args.repo.mkdir(parents=True,exist_ok=True);shutil.copy2(target,source)
  d=args.repo/'data';d.mkdir(exist_ok=True);shutil.copy2(ROOT/'data/fct-2013.json',d/'fct-2013.json')
 print('Staged JS:',target,'; changes:',len(changes));print('Review generated/cell-diff.csv before committing.')
if __name__=='__main__':main()
