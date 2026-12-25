"""Lager data/<x>-<y>.json (zoom 7-ruter) med skuterløyper og steder fra en filtrert OSM-fil.
Bruk: loyper.py inn.osm.pbf ut-mappe"""
import sys, os, json, math, glob, datetime
import osmium

Z = 7
SN = ('yes', 'designated', 'permissive')
MIN_WAYS = 2000   # færre enn dette betyr at noe er galt: behold gamle data


def tile(lon, lat):
    r = math.radians(lat)
    return (int((lon + 180) / 360 * 2 ** Z),
            int((1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * 2 ** Z))


def kind(t):
    if t.get('tourism') in ('wilderness_hut', 'alpine_hut'): return 'hut'
    return {'shelter': 'shelter', 'fuel': 'fuel'}.get(t.get('amenity'))


class Rels(osmium.SimpleHandler):
    def __init__(self):
        super().__init__(); self.ways = set(); self.poi = {}
    def relation(self, r):
        if r.tags.get('route') == 'snowmobile':
            self.ways.update(m.ref for m in r.members if m.type == 'w')
        elif kind(r.tags):
            m = next((m.ref for m in r.members if m.type == 'w'), None)
            if m: self.poi[m] = (r.id, dict(r.tags))


class Data(osmium.SimpleHandler):
    def __init__(self, rels):
        super().__init__(); self.r = rels; self.t = {}; self.p = {}
    def add_poi(self, oid, tags, lon, lat):
        g = tags.get
        self.p[oid] = (tile(lon, lat), [oid, kind(tags), g('name', ''), g('operator', ''), g('description') or g('note') or '',
                       g('website', ''), g('ele', ''), g('beds', ''), round(lon, 5), round(lat, 5)])
    def node(self, n):
        if kind(n.tags): self.add_poi('node/%d' % n.id, n.tags, n.location.lon, n.location.lat)
    def way(self, w):
        c = [(n.lon, n.lat) for n in w.nodes if n.location.valid()]
        if not c: return
        t = w.tags; g = t.get
        mid = ((min(a for a, _ in c) + max(a for a, _ in c)) / 2, (min(b for _, b in c) + max(b for _, b in c)) / 2)
        if kind(t): self.add_poi('way/%d' % w.id, t, *mid)
        if w.id in self.r.poi:
            rid, rt = self.r.poi[w.id]; self.add_poi('relation/%d' % rid, rt, *mid)
        sn = g('snowmobile', '')
        if len(c) < 2 or sn == 'no' or not (sn in SN or g('piste:type') == 'snowmobile' or w.id in self.r.ways): return
        q = [(round(a * 1e5), round(b * 1e5)) for a, b in c]
        d = [q[0][0], q[0][1]]
        for a, b in zip(q, q[1:]): d += [b[0] - a[0], b[1] - a[1]]
        self.t[w.id] = ({tile(*x) for x in c}, [w.id, g('name', ''), g('ref', ''), sn if sn in SN else 'designated',
                        g('operator', ''), g('description') or g('note') or '', g('website', ''), d])


def main(src, out):
    r = Rels(); r.apply_file(src)
    d = Data(r); d.apply_file(src, locations=True)
    if len(d.t) < int(os.environ.get('MIN_WAYS', MIN_WAYS)): sys.exit('Bare %d løyper, avbryter' % len(d.t))
    tiles = {}
    for i in sorted(d.t):
        for k in d.t[i][0]: tiles.setdefault(k, ([], []))[0].append(d.t[i][1])
    for i in sorted(d.p):
        tiles.setdefault(d.p[i][0], ([], []))[1].append(d.p[i][1])
    os.makedirs(out, exist_ok=True)
    for f in glob.glob(out + '/*.json'): os.remove(f)
    dump = lambda o, f: open(os.path.join(out, f), 'w', encoding='utf-8').write(json.dumps(o, ensure_ascii=False, separators=(',', ':')))
    size = 0
    for (x, y), (t, p) in sorted(tiles.items()):
        s = '{"t":[\n' + ',\n'.join(json.dumps(e, ensure_ascii=False, separators=(',', ':')) for e in t) + '],"p":[\n' + \
            ',\n'.join(json.dumps(e, ensure_ascii=False, separators=(',', ':')) for e in p) + ']}'
        open('%s/%d-%d.json' % (out, x, y), 'w', encoding='utf-8').write(s); size += len(s)
    dump({'z': Z, 'dato': datetime.date.today().isoformat(), 'loyper': len(d.t), 'steder': len(d.p),
          'ruter': ['%d-%d' % k for k in sorted(tiles)]}, 'index.json')
    print(len(d.t), 'løyper', len(d.p), 'steder', len(tiles), 'ruter', size // 1024, 'kB')


main(*sys.argv[1:3])
