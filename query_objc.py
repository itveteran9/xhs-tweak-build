import json,sys,re
from pathlib import Path
d=json.loads(Path(__file__).with_name('objc_metadata.json').read_text(encoding='utf8'))
cs=d['classes']
expr=sys.argv[1] if len(sys.argv)>1 else 'Comment'
mode=sys.argv[2] if len(sys.argv)>2 else 'names'
for c in cs:
    if mode=='names':
        if re.search(expr,c['name'],re.I):print(c['name'])
    elif mode=='full':
        if re.search(expr,c['name'],re.I):print(json.dumps(c,ensure_ascii=False,indent=2))
    else:
        matches=[m for k in ('methods','class_methods') for m in c[k] if re.search(expr,m['selector'],re.I)]
        if matches:print(c['name'],json.dumps(matches,ensure_ascii=False))
