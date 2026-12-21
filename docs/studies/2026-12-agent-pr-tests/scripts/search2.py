import json,subprocess,time,sys
repos="""simonw/llm simonw/sqlite-utils simonw/datasette PrefectHQ/fastmcp modelcontextprotocol/python-sdk openai/openai-agents-python encode/httpx Textualize/rich Textualize/textual pallets/click python-attrs/attrs more-itertools/more-itertools tobymao/sqlglot marshmallow-code/marshmallow hynek/structlog fastapi/typer fastapi/fastapi fastapi/sqlmodel Kludex/starlette narwhals-dev/narwhals pypa/pipx pypa/packaging pytest-dev/pytest pre-commit/pre-commit python-poetry/poetry pdm-project/pdm jazzband/pip-tools getmoto/moto Delgan/loguru tqdm/tqdm psf/requests urllib3/urllib3 psf/black mkdocs/mkdocs UKGovernmentBEIS/inspect_ai Arize-ai/openinference py-why/dowhy PrimeIntellect-ai/verifiers BerriAI/litellm dlt-hub/dlt langchain-ai/langgraph huggingface/smolagents huggingface/huggingface_hub crewAIInc/crewAI browser-use/browser-use Aider-AI/aider ibis-project/ibis networkx/networkx python/mypy pydantic/pydantic-ai pydantic/logfire-python-sdk anthropics/anthropic-sdk-python openai/openai-python jupyter-server/jupyter_server opensanctions/opensanctions microsoft/semantic-link-labs basetenlabs/truss yutto-dev/yutto graphite-project/carbon BittyTax/BittyTax miketheman/pytest-socket alyf-de/eu_einvoice mandiant/speakeasy goruck/home-generative-agent ipspace/netlab commit-check/commit-check marimo-team/marimo stanfordnlp/dspy instructor-ai/instructor Kludex/uvicorn joke2k/faker pytest-dev/pytest-mock hgrecco/pint python-jsonschema/jsonschema pyca/cryptography sphinx-doc/sphinx cookiecutter/cookiecutter Pylons/waitress encode/django-rest-framework django/django wagtail/wagtail celery/celery boto/boto3 aws/aws-cli scrapy/scrapy python-telegram-bot/python-telegram-bot Rapptz/discord.py streamlink/streamlink yt-dlp/yt-dlp beetbox/beets borgbackup/borg pyinstaller/pyinstaller python-pillow/Pillow ansible/ansible saltstack/salt""".split()
signals={'copilot':'author:app/copilot-swe-agent','claude':'"Claude Code"','claude_co':'"Co-Authored-By: Claude"','devin':'author:app/devin-ai-integration','codex':'codex'}
out={}
for k,s in signals.items():
  items=[]
  for i in range(0,len(repos),8):
    rq=' '.join('repo:'+r for r in repos[i:i+8])
    q=f'{s} {rq} is:pr is:merged created:>=2026-01-01'
    for page in range(1,4):
      for a in range(4):
        p=subprocess.run(['gh','api','-X','GET','search/issues','-f',f'q={q}','-f','per_page=100','-f',f'page={page}'],capture_output=True,text=True)
        if p.returncode==0: break
        print('err',p.stderr[:100],file=sys.stderr); time.sleep(45)
      else: break
      d=json.loads(p.stdout); items+=d['items']
      print(k,i,page,len(d['items']),d['total_count'],file=sys.stderr,flush=True)
      time.sleep(6)
      if len(d['items'])<100: break
  out[k]=[{'url':x['html_url'],'repo':x['repository_url'].split('repos/')[1],'title':x['title'],'user':x['user']['login'],'created':x['created_at'],'body':(x.get('body') or '')[:3000]} for x in items]
  json.dump(out,open('search_targeted.json','w'))
