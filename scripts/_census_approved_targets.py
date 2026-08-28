import urllib.request, json, time, collections

recs = json.load(open('experiments/prefilter_recall/_chembl_approved_mechanisms_raw.json', encoding='utf-8'))
by_target = collections.defaultdict(set)
for m in recs:
    tid = m.get('target_chembl_id')
    mid = m.get('molecule_chembl_id')
    if tid and mid:
        by_target[tid].add(mid)

target_ids = list(by_target.keys())
print('total unique target ids:', len(target_ids))

meta = {}
batch = 50
for i in range(0, len(target_ids), batch):
    chunk = target_ids[i:i+batch]
    ids_str = ','.join(chunk)
    url = f'https://www.ebi.ac.uk/chembl/api/data/target.json?target_chembl_id__in={ids_str}&limit=1000'
    data = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                data = json.loads(r.read())
            break
        except Exception as e:
            print('retry', e)
            time.sleep(5)
    if data is None:
        continue
    for t in data.get('targets', []):
        meta[t['target_chembl_id']] = {
            'pref_name': t.get('pref_name'),
            'target_type': t.get('target_type'),
            'organism': t.get('organism'),
        }
    print(f'  processed {min(i+batch,len(target_ids))}/{len(target_ids)}')
    time.sleep(0.3)

with open('experiments/prefilter_recall/_chembl_target_meta.json', 'w', encoding='utf-8') as f:
    json.dump(meta, f)

sp_human = [tid for tid, m in meta.items() if m['target_type'] == 'SINGLE PROTEIN' and m['organism'] == 'Homo sapiens']
print('SINGLE PROTEIN + Homo sapiens targets:', len(sp_human))

# distribution by molecule count
counts = sorted(((tid, len(by_target[tid])) for tid in sp_human), key=lambda x: -x[1])
print('top 20 by approved-molecule count:')
for tid, c in counts[:20]:
    print(f'  {tid} {meta[tid]["pref_name"]}: {c} approved molecules')
print('targets with >=1 approved molecule:', len(counts))
print('targets with >=2:', sum(1 for _, c in counts if c >= 2))
print('targets with >=3:', sum(1 for _, c in counts if c >= 3))
