#!/usr/bin/env python3
"""Contrôle d'homogénéité des exercices (QCM et textes à trous).

Repère les indices qui trahissent la bonne réponse sans connaître le cours :
- QCM : parenthèses, guillemets, chiffres ou deux-points/point-virgule présents
  seulement sur la bonne réponse (ou seulement sur toutes les autres : « ! »),
  bonne réponse nettement plus longue, ponctuation finale ou majuscule isolée,
  choix en double, nombre de choix ou index de bonne réponse invalide ;
- QCM : approximation (« près de », « plus de », « environ », « de … à ») sur la seule bonne réponse ;
- trous : réponses datées/chiffrées sans aucun leurre de même nature (et l'inverse),
  leurre identique à une réponse.

Usage :
  python3 tools/homogeneite.py [data.json | paquet.json ...] [--prefixe geopo-x] [--tout]
Sans argument : data.json du dépôt. Un fichier peut être data.json ({"decks":{...}}),
un paquet seul ({"id":..., "items":[...]}) ou une sortie db_list (une ligne JSON par document).
Les cas déjà examinés et acceptés sont listés dans tools/homogeneite_ok.json
(« <id paquet>/<id item> » ou « <id paquet>/#<position> ») ; --tout les affiche quand même.
Code de sortie : 0 si aucun nouveau signalement, 1 sinon.
"""
import json, re, sys, os
from collections import Counter

ICI = os.path.dirname(os.path.abspath(__file__))
DIG = re.compile(r'\d')
APPROX = re.compile(r"(près de|plus de|moins de|environ|jusqu'à|au moins|presque|de \d[^à]{0,25} à )", re.I)
CHIFFRE = re.compile(r"\d[\d  ,.]*\s?(%|Md|M€|M\$|millions?|milliards?|km|hommes|morts)", re.I)
DATE = re.compile(r'\b(1[5-9]\d\d|20\d\d)\b|\b\d{1,2}(er)? (janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\b', re.I)

def feats(s):
    return {'par': '(' in s, 'quo': '«' in s or '“' in s or '"' in s, 'dig': bool(DIG.search(s)),
            'colon': ' : ' in s or ' ; ' in s, 'L': len(s)}

def qcm(it):
    why = []
    c = it.get('choix') or []
    b = it.get('bonne', 0)
    if not 3 <= len(c) <= 4: why.append('nb-choix')
    if not isinstance(b, int) or not 0 <= b < len(c): return why + ['bonne-invalide']
    if len({x.strip().lower() for x in c}) < len(c): why.append('doublon')
    g = feats(c[b]); o = [feats(x) for i, x in enumerate(c) if i != b]
    if not o: return why
    for k in ('par', 'quo', 'dig', 'colon'):
        if g[k] and not any(x[k] for x in o): why.append(k)
        if not g[k] and all(x[k] for x in o): why.append('!' + k)
    mx = max(x['L'] for x in o)
    if g['L'] > 1.6 * mx and g['L'] - mx > 15: why.append('long')
    fin = lambda s: s.rstrip()[-1:] in '.!?…'
    if fin(c[b]) and not any(fin(x) for i, x in enumerate(c) if i != b): why.append('point-final')
    autres = [x for i, x in enumerate(c) if i != b]
    if all(x[:1].isalpha() for x in c) and c[b][:1].isupper() != autres[0][:1].isupper() \
            and all(x[:1].isupper() == autres[0][:1].isupper() for x in autres): why.append('majuscule')
    if APPROX.match(c[b]) and not any(APPROX.match(x) for x in autres): why.append('approx')
    return why

def trous(it):
    why = []
    rep = [r.split('|')[0].strip() for r in re.findall(r'\{\{(.+?)\}\}', it.get('texte', ''))]
    le = [x.strip() for x in it.get('leurres') or []]
    if not rep: return ['sans-trou']
    if not le: return why
    nat = lambda s: bool(DATE.search(s) or CHIFFRE.search(s) or re.fullmatch(r'[\d  ,.]+', s))
    rd = sum(nat(r) for r in rep)
    ld = sum(nat(x) for x in le)
    if rd and not ld: why.append('dates-sans-leurre-date')
    if ld and not rd: why.append('leurre-date-isole')
    if {x.lower() for x in le} & {r.lower() for r in rep}: why.append('leurre=reponse')
    return why

def paquets(chemin):
    txt = open(chemin, encoding='utf-8').read()
    try:
        o = json.loads(txt)
        if 'decks' in o: return o['decks']
        if 'items' in o: return {o.get('id', os.path.basename(chemin)): o}
    except json.JSONDecodeError:
        pass
    D = {}
    for l in txt.splitlines():
        l = l.strip()
        if l.startswith('{'):
            try: o = json.loads(l)
            except json.JSONDecodeError: continue
            if isinstance(o.get('data'), dict) and 'items' in o['data']: D[o.get('id')] = o['data']
    return D

def main(a):
    tout = '--tout' in a
    pref = a[a.index('--prefixe') + 1] if '--prefixe' in a else ''
    fichiers = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or a[i - 1] != '--prefixe')]
    if not fichiers: fichiers = [os.path.join(ICI, '..', 'data.json')]
    try: ok = set(json.load(open(os.path.join(ICI, 'homogeneite_ok.json'), encoding='utf-8')).get('acceptes', []))
    except FileNotFoundError: ok = set()
    n = Counter(); sig = []
    for f in fichiers:
        for did, dk in paquets(f).items():
            if not str(did).startswith(pref): continue
            for ix, it in enumerate(dk.get('items', [])):
                t = it.get('type')
                if t not in ('qcm', 'trous'): continue
                n[t] += 1
                why = qcm(it) if t == 'qcm' else trous(it)
                if not why: continue
                cle = f"{did}/{it.get('id') or '#%d' % ix}"
                if cle in ok and not tout: n['acceptes'] += 1; continue
                sig.append((cle, why, it.get('choix') or [it.get('texte'), it.get('leurres')]))
    print(f"QCM {n['qcm']} · trous {n['trous']} · déjà acceptés {n['acceptes']} · signalés {len(sig)}")
    if sig:
        print('Motifs :', dict(Counter(w for _, why, _ in sig for w in why)))
        for cle, why, c in sig: print(f"- {cle} [{', '.join(why)}] {json.dumps(c, ensure_ascii=False)}")
    return 1 if sig else 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
