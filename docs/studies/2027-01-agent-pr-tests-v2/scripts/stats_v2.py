"""Confidence intervals and per-PR spread for v2. Reads results.csv and per_function.csv,
writes stats.json. Wilson 95% intervals; Fisher exact test (two-sided) for agent vs human;
exact McNemar (binomial on discordant pairs) for the matched pairs."""
import os, csv, json, math, statistics, collections
STUDY = os.environ.get('STUDY_DIR', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
rows = list(csv.DictReader(open(STUDY + '/results.csv')))
fns = list(csv.DictReader(open(STUDY + '/per_function.csv')))

def wilson(k, n, z=1.96):
    if n == 0: return None
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0, c - h), 3), round(min(1, c + h), 3)]

def comb(n, k): return math.comb(n, k)
def fisher(a, b, c, d):
    """two-sided Fisher exact for [[a,b],[c,d]]"""
    n1, n2, m = a + b, c + d, a + c; N = n1 + n2
    def p(x): return comb(n1, x) * comb(n2, m - x) / comb(N, m)
    p0 = p(a); lo, hi = max(0, m - n2), min(n1, m)
    return round(sum(p(x) for x in range(lo, hi + 1) if p(x) <= p0 * (1 + 1e-9)), 3)
def mcnemar(b, c):
    n = b + c
    if n == 0: return 1.0
    k = min(b, c); return round(min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n), 3)

S = {}
clean = lambda g, a=None: [x for x in rows if x['group'] == g and (a is None or x['agent'] == a) and x['verdict'] in ('discriminating', 'non-discriminating')]
def rate(l):
    k = sum(1 for x in l if x['verdict'] == 'non-discriminating'); n = len(l)
    return {'non_discriminating': k, 'clean': n, 'rate': round(k / n, 3) if n else None, 'wilson95': wilson(k, n)}
A, H = clean('agent'), clean('human')
S['pr_level'] = {'agent': rate(A), 'human': rate(H)}
ka, kh = S['pr_level']['agent']['non_discriminating'], S['pr_level']['human']['non_discriminating']
S['pr_level']['fisher_p'] = fisher(ka, len(A) - ka, kh, len(H) - kh)
S['by_agent'] = {a: rate(clean('agent', a)) for a in sorted({x['agent'] for x in A})}
# matched pairs
hu = {x['pr_url']: x for x in H}
P = [(x, hu[x['paired_human']]) for x in A if x['paired_human'] in hu]
b = sum(1 for a, h in P if a['verdict'] == 'non-discriminating' and h['verdict'] != 'non-discriminating')
c = sum(1 for a, h in P if h['verdict'] == 'non-discriminating' and a['verdict'] != 'non-discriminating')
S['pairs'] = {'n': len(P), 'agent_nd': sum(1 for a, h in P if a['verdict'] == 'non-discriminating'), 'human_nd': sum(1 for a, h in P if h['verdict'] == 'non-discriminating'),
              'agent_only_nd': b, 'human_only_nd': c, 'mcnemar_exact_p': mcnemar(b, c)}
# per function, pooled and per PR
def fstats(g):
    l = [f for f in fns if f['group'] == g]; k = sum(1 for f in l if f['passes_on_old'] == 'yes')
    by = collections.defaultdict(lambda: [0, 0])
    for f in l: by[f['pr_url']][0] += 1; by[f['pr_url']][1] += f['passes_on_old'] == 'yes'
    shares = [p / n for n, p in by.values()]; sizes = sorted(by.values(), key=lambda v: -v[1])
    top = sorted(by.items(), key=lambda kv: -kv[1][1])[:5]
    rest = [v for u, v in by.items() if u not in {u for u, _ in top}]
    return {'functions': len(l), 'pass_on_old': k, 'pooled_share': round(k / len(l), 3) if l else None, 'pooled_wilson95_ignores_clustering': wilson(k, len(l)),
            'prs': len(by), 'prs_with_any_pass_on_old': sum(1 for v in by.values() if v[1]),
            'per_pr_share_median': round(statistics.median(shares), 3) if shares else None, 'per_pr_share_mean': round(statistics.mean(shares), 3) if shares else None,
            'functions_per_pr_median': statistics.median([v[0] for v in by.values()]) if by else None,
            'top5_prs_by_pass_on_old': [{'pr_url': u, 'functions': v[0], 'pass_on_old': v[1]} for u, v in top],
            'share_of_pass_on_old_from_top5': round(sum(v[1] for _, v in top) / k, 3) if k else None,
            'pooled_share_without_top5': round(sum(v[1] for v in rest) / sum(v[0] for v in rest), 3) if rest else None}
S['per_function'] = {'agent': fstats('agent'), 'human': fstats('human')}
# cluster bootstrap over PRs (new test functions in one PR are not independent)
import random
random.seed(20270101)
def per_pr(g):
    by = collections.defaultdict(lambda: [0, 0])
    for f in fns:
        if f['group'] == g: by[f['pr_url']][0] += 1; by[f['pr_url']][1] += f['passes_on_old'] == 'yes'
    return list(by.values())
pa, ph = per_pr('agent'), per_pr('human')
def boot(l):
    x = [random.choice(l) for _ in l]; return sum(v[1] for v in x) / sum(v[0] for v in x)
B = 2000; da = []; dh = []; dd = []
for _ in range(B):
    a1, h1 = boot(pa), boot(ph); da.append(a1); dh.append(h1); dd.append(h1 - a1)
q = lambda l: [round(sorted(l)[int(0.025 * B)], 3), round(sorted(l)[int(0.975 * B) - 1], 3)]
S['per_function']['agent']['pooled_cluster_bootstrap95'] = q(da)
S['per_function']['human']['pooled_cluster_bootstrap95'] = q(dh)
S['per_function']['human_minus_agent_cluster_bootstrap95'] = q(dd)

dm = []
for _ in range(B):
    xa = [random.choice(pa) for _ in pa]; xh = [random.choice(ph) for _ in ph]
    dm.append(statistics.mean(v[1] / v[0] for v in xh) - statistics.mean(v[1] / v[0] for v in xa))
S['per_function']['per_pr_mean_human_minus_agent_bootstrap95'] = q(dm)
anya, anyh = sum(1 for v in pa if v[1]), sum(1 for v in ph if v[1])
S['per_function']['prs_with_any_pass_on_old'] = {'agent': [anya, len(pa)], 'human': [anyh, len(ph)], 'agent_wilson95': wilson(anya, len(pa)), 'human_wilson95': wilson(anyh, len(ph)),
    'fisher_p': fisher(anya, len(pa) - anya, anyh, len(ph) - anyh)}
json.dump(S, open(STUDY + '/stats.json', 'w'), indent=1); print(json.dumps(S, indent=1))
