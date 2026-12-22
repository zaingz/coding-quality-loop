"""Draw the v2 run list from selected_v2.json (all eligible) and repo_precheck.json.
Repos that fail the precheck are dropped. Then, per remaining repo:
  - Cursor, OpenAI Codex, Copilot coding agent, Devin: up to 2 most recent eligible PRs per agent.
  - Claude Code: 1 most recent eligible PR, in a seeded random sample of N_CLAUDE repos
    (Claude Code PRs outnumber the others about 9 to 1, so without a cap the sample would be mostly Claude).
Every eligible human PR in a sampled repo stays in that repo's human pool.
Writes run_v2.json (same shape as selected_v2.json) and sample_stats.json."""
import json,random,collections,os
N_CLAUDE=int(os.environ.get('N_CLAUDE','120')); SEED=20270101
sel=json.load(open('selected_v2.json')); C=json.load(open('candidates_v2.json')); pre=json.load(open('repo_precheck.json'))
ok=[r for r in sorted(sel) if pre.get(r)=='']
out={}; random.seed(SEED)
claude_repos=[r for r in ok if any(C[u]['agent']=='Claude Code' for u in sel[r]['agent'])]
pick_claude=set(random.sample(claude_repos,min(N_CLAUDE,len(claude_repos))))
# Stage 2 (added after stage 1 gave fewer than 150 clean agent PRs): N_CLAUDE_EXTRA more
# Claude Code repos, drawn with the next seed from the repos stage 1 did not pick.
N_EXTRA=int(os.environ.get('N_CLAUDE_EXTRA','0'))
rest=[r for r in claude_repos if r not in pick_claude]; random.seed(SEED+1)
pick_claude|=set(random.sample(rest,min(N_EXTRA,len(rest))))
for r in ok:
    by=collections.defaultdict(list)
    for u in sel[r]['agent']: by[C[u]['agent']].append(u)   # already most recent first
    us=[]
    for a,l in by.items():
        if a=='Claude Code':
            if r in pick_claude: us+=l[:1]
        else: us+=l[:2]
    if us: out[r]={'agent':sorted(us,key=lambda u:C[u]['merged'],reverse=True),'human':sel[r]['human']}
json.dump(out,open('run_v2.json','w'),indent=1)
cnt=collections.Counter(C[u]['agent'] for s in out.values() for u in s['agent'])
st={'repos_eligible':len(sel),'repos_precheck_ok':len(ok),'precheck_reasons':dict(collections.Counter((v.split('(')[0].strip() or 'ok') for v in pre.values())),
    'claude_repos_available':len(claude_repos),'claude_repos_sampled':len(pick_claude),'claude_extra_stage2':N_EXTRA,'repos_in_run':len(out),'agent_prs_in_run':dict(cnt),'agent_prs_total':sum(cnt.values())}
json.dump(st,open('sample_stats.json','w'),indent=1); print(json.dumps(st,indent=1))
