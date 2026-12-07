#!/usr/bin/env python3
"""Patch existing v6 JS without changing its layout. Run with Python 3.9+."""
import argparse,json,pathlib,re,csv,collections,subprocess,shutil,hashlib,urllib.request
ROOT=pathlib.Path(__file__).resolve().parents[1]
DATA=json.loads((ROOT/'data/fct-2013.json').read_text(encoding='utf-8'))
FIELD_DEFINITIONS=json.loads((ROOT/'data/field-definitions.json').read_text(encoding='utf-8'))
BN={'02_0015':'মসুর ডাল, সিদ্ধ, লবণ ছাড়া','01_0037':'ভাত, BR-28, সিদ্ধ, লবণ ছাড়া','01_0038':'ভাত, ঢেঁকিছাঁটা বাদামি চাল, সিদ্ধ, লবণ ছাড়া','01_0039':'ভাত, বাদামি চাল, সিদ্ধ, লবণ ছাড়া','01_0040':'ভাত, সুগন্ধি আতপ চাল, সিদ্ধ, লবণ ছাড়া','01_0041':'ভাত, আতপ চাল, সিদ্ধ, লবণ ছাড়া','03_0001':'ডাঁটা, কাঁচা','03_0048':'করলা ভাজি'}
ALT={'fibre_g':'crude_fibre_g','beta_carotene_mcg':'beta_carotene_only_mcg','vitamin_e_mg':'alpha_tocopherol_mg','niacin_mg':'niacin_only_mg'}
ANNEX_LABELS={
 'ALA':'Alanine','ARG':'Arginine','ASP':'Aspartic acid','CHOL':'Cholesterol',
 'CYS':'Cystine','DPPH':'DPPH antioxidant capacity','FAMS':'Total monounsaturated fatty acids',
 'FAPU':'Total polyunsaturated fatty acids','FASAT':'Total saturated fatty acids',
 'GLU':'Glutamic acid','GLY':'Glycine','HIS':'Histidine','ILE':'Isoleucine',
 'LEU':'Leucine','LYS':'Lysine','MET':'Methionine','ORAC':'ORAC antioxidant capacity',
 'OXALAC':'Oxalic acid','PHYTAC':'Phytic acid','PHE':'Phenylalanine','PRO':'Proline',
 'SER':'Serine','SUGAR':'Total sugars','THR':'Threonine','TPC':'Total phenolic content',
 'TRP':'Tryptophan','TYR':'Tyrosine','VAL':'Valine'
}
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

def replace_function(s,name,repl):
 pattern=rf'function {re.escape(name)}\([^)]*\)\s*\{{.*?(?=\r?\n(?:function|const|let|var)\s)'
 return replace_once(s,pattern,lambda m:repl+'\n',name)

def apply(s):
 m=re.search(r'const FOODS\s*=\s*(\[.*?\]);',s,re.S)
 if not m: raise ValueError('FOODS array missing')
 old=json.loads(m[1]);new,changes=merge(old)
 s=s[:m.start(1)]+json.dumps(new,ensure_ascii=False,separators=(',',':'))+s[m.end(1):]
 # Correct display names while retaining other curated Bengali aliases.
 s=replace_function(s,'nameEn','function nameEn(f){return f?.name_en||f?.english||"";}')
 s=replace_function(s,'nameBn','function nameBn(f){const fixes='+json.dumps(BN,ensure_ascii=False)+';const x=CANONICAL_NAMES[f?.code];return fixes[f?.code]||(x&&x.bn)||f?.name_bn||f?.bengali||f?.name_en||f?.code||"খাবার";}')
 # Keep the existing key schema; label FCT definitions accurately.
 for a,b in [
  ('"carb_g","কার্বোহাইড্রেট","g"','"carb_g","উপলব্ধ কার্বোহাইড্রেট","g"'),
  ('"fibre_g","ডায়েটারি ফাইবার","g"','"fibre_g","Crude fibre (অপরিশোধিত আঁশ)","g"'),
  ('"vitamin_a_mcg","ভিটামিন A","µg"','"vitamin_a_mcg","Vitamin A (RAE)","µg"'),
  ('"beta_carotene_mcg","বিটা-ক্যারোটিন","µg"','"beta_carotene_mcg","Beta-carotene equivalents","µg"'),
  ('"vitamin_e_mg","ভিটামিন E","mg"','"vitamin_e_mg","Vitamin E (α-TE)","mg"'),
  ('"niacin_mg","নায়াসিন","mg"','"niacin_mg","Niacin equivalents","mg"')
 ]:s=s.replace(a,b)
 s=s.replace('Bangladesh Food Composition Database Pro v6','Bangladesh Food Composition Database Pro v7 (FCT source audit)')
 s=s.replace('V6','V7')
 s=s.replace('"Total Carbohydrate"','"Available carbohydrate"').replace('"Dietary Fiber"','"Crude fibre"')
 # Null means incomplete, never a known zero or complete total.
 s=replace_once(s,r'function plateTotals\(\)\s*\{.*?\n\}',lambda m:'''function plateTotals(){
 const t={}; NUTRIENTS.forEach(m=>{const k=m[0];let sum=0,complete=plate.length>0;for(const x of plate){const f=FOODS.find(z=>z.code===x.code);const v=gramsValue(f?.[k],x.grams);if(v===null){complete=false;}else{sum+=v;}}t[k]=complete?sum:null;});return t;
}''','plateTotals')
 s=replace_once(s,r'function plateCheckHTML\(t\)\s*\{.*?\n\}',lambda m:'''function plateCheckHTML(t){
 if(Object.values(t).some(v=>v===null))return `<p class="bd-note">Incomplete nutrient coverage: missing/trace/alternative-method values are not treated as zero. Clinical summary withheld.</p>`;
 const notes=[];
 if((t.fibre_g||0)>=8) notes.push(["✓","ফাইবার ভালো মাত্রায় আছে","good"]);
 else notes.push(["○","ফাইবার আরও বাড়ানো যেতে পারে","neutral"]);
 if((t.sodium_mg||0)>=800) notes.push(["⚠","সোডিয়াম তুলনামূলক বেশি","warn"]);
 if((t.protein_g||0)>=20) notes.push(["✓","প্রোটিনের পরিমাণ উল্লেখযোগ্য","good"]);
 if((t.energy_kcal||0)>=800) notes.push(["⚠","মোট energy বেশি; meal context বিবেচনা করুন","warn"]);
 return `<div class="bd-platecheck"><h3>Quick Plate Check</h3>${notes.map(n=>`<div class="${n[2]}"><b>${n[0]}</b><span>${n[1]}</span></div>`).join("")}<small>এটি nutrient-based screening cue; ব্যক্তিগত medical advice নয়।</small></div>`;
}''','plateCheckHTML')
 # Explicit provenance in the nutrient details; do not substitute alternate values into primary fields.
 units=json.dumps({k:v['unit'] for k,v in FIELD_DEFINITIONS['annex'].items()},ensure_ascii=False,separators=(',',':'))
 labels=json.dumps(ANNEX_LABELS,ensure_ascii=False,separators=(',',':'))
 s=replace_once(s,r'function nutritionTab\(f\)\s*\{.*?\n\}',lambda m:'''function nutritionTab(f){
 const md=f.nutrient_metadata||{}, a=f.annex||{};
 const annexUnits='''+units+''', annexNames='''+labels+''';
 const render=(k,v,unit)=>`<div><span>${esc(k)}</span><b>${v.status==="trace"?"Tr":v.status==="missing"?"—":esc(v.raw)}</b><small>${esc(unit)} · PDF p.${v.pdf_page??"—"}${v.alternative_tag?" · alternative method "+esc(v.alternative_tag):v.status==="bracketed"?" · quality flag":""}</small></div>`;
 const primary=NUTRIENTS.map(m=>render(m[1],md[m[0]]||{status:"missing",raw:"",pdf_page:null},m[2]+"/100g")).join("");
 const annex=Object.entries(a).map(([k,v])=>{const m=k.match(/^F(\\d+)D(\\d+)(?:(?:CN|N)(\\d+))?$/);const label=annexNames[k]||(m?`Fatty acid C${m[1]}:${m[2]}${m[3]?` n-${m[3]}`:""}`:k);return render(label,v,`${annexUnits[k]||"unit unavailable"}/100g`);}).join("");
 return `<p class="bd-note">Source: FCT Bangladesh 2013 · 100 g edible portion. Tr = trace; — = missing; [ ] = alternative method or low quality. Recipe-calculated: ${f.recipe_calculated?"yes":"no"}. Crude fibre is not dietary fibre.</p><div class="bd-fullnut">${primary}</div>${annex?`<h3>FCT annex components</h3><div class="bd-fullnut">${annex}</div>`:""}`;
}''','nutritionTab')
 # Preserve numeric zero in CSV and withhold food contribution percentages when any value is unknown.
 s=replace_once(s,r'function contributionHTML\(key\)\s*\{.*?\n\}',lambda m:'''function contributionHTML(key){
 const values=plate.map(x=>{const f=FOODS.find(z=>z.code===x.code);return {x,f,v:gramsValue(f?.[key],x.grams)}});if(values.some(o=>o.v===null))return `<p class="bd-note">Contribution percentages unavailable: nutrient coverage is incomplete.</p>`;const total=values.reduce((a,b)=>a+b.v,0);
 return `<div class="bd-contrib">${values.sort((a,b)=>b.v-a.v).map(o=>{const p=total?o.v/total*100:0;return `<div><span>${esc(nameBn(o.f)||o.x.code)}</span><div><i style="width:${Math.min(100,p)}%"></i></div><b>${Math.round(p)}%</b></div>`}).join("")}</div>`;
}''','contributionHTML')
 s=replace_once(s,r'function exportPlateCSV\(\)\s*\{.*?\n\}',lambda m:'''function exportPlateCSV(){
 const rows=[["Food","Code","Grams","Calories","Protein_g","Carb_g","Fat_g","Fibre_g"]];
 plate.forEach(x=>{const f=FOODS.find(z=>z.code===x.code);const csvValue=k=>{const v=gramsValue(f?.[k],x.grams);return v===null?"":v;};rows.push([f?.english||"",x.code,x.grams,csvValue("energy_kcal"),csvValue("protein_g"),csvValue("carb_g"),csvValue("fat_g"),csvValue("fibre_g")]);});
 downloadCSV(rows,"my-plate.csv");
}''','exportPlateCSV')
 return s,changes,old,new

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=pathlib.Path,default=pathlib.Path.cwd());p.add_argument('--download',action='store_true',help='Download existing v6 JS from public GitHub if missing');p.add_argument('--write',action='store_true',help='Replace repo JS after validation; otherwise stage output only');args=p.parse_args()
 source=args.repo/'bangladesh-food-composition-blogger.js'
 if source.exists():raw=source.read_bytes()
 elif args.download:raw=urllib.request.urlopen('https://raw.githubusercontent.com/probalsarpv-byte/bangladesh-food-composition-blogger/main/bangladesh-food-composition-blogger.js',timeout=30).read()
 else:raise SystemExit('Existing JS missing. Use --repo PATH or --download.')
 s=raw.decode('utf-8-sig').replace('\r\r\n','\n').replace('\r\n','\n').replace('\r','\n'); updated,changes,old,new=apply(s); updated=re.sub(r'(?m)^[ \t]+$','',updated)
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
