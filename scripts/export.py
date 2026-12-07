import json,csv,pathlib,collections
r=pathlib.Path(__file__).resolve().parents[1]; fs=json.loads((r/'data/fct-2013.json').read_text()); keys=list(fs[0]['nutrients']); old=dict(zip(keys,[353,352,352,353,353,353,353,353,350]+[318]*8+[206]*11)); assert len(keys)==28
with (r/'reports/coverage.csv').open('w',encoding='utf-8-sig',newline='') as h:
 w=csv.writer(h);w.writerow(['field','v6_numeric_fields','fct_numeric_extracted','trace','blank','bracketed']);
 for k in keys:
  c=collections.Counter(f['nutrients'][k]['status'] for f in fs);w.writerow([k,old[k],c['reported']+c['bracketed'],c['trace'],c['missing'],c['bracketed']])
with (r/'data/fct-2013-long.csv').open('w',encoding='utf-8-sig',newline='') as h:
 w=csv.writer(h);w.writerow(['code','english','bengali_roman','section','field','value','status','raw','pdf_page','alternative_tag']);
 for f in fs:
  for section in ('nutrients','annex'):
   for k,v in f[section].items():w.writerow([f['code'],f['english'],f['bengali_roman'],section,k,v['value'],v['status'],v['raw'],v['pdf_page'],v.get('alternative_tag','')])
print('numeric total',sum(v['value'] is not None for f in fs for v in f['nutrients'].values()),'old',sum(old.values()))
