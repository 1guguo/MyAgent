import requests

# Step 1: Create session
print("Step 1: Creating session...")
resp = requests.post('http://localhost:8000/api/sessions', json={})
session = resp.json()
sid = session['id']
print(f'  Created session: {sid}')

# Step 2: Chat via SSE
print(f'Step 2: Chat via SSE...')
with requests.post(
    f'http://localhost:8000/api/sessions/{sid}/chat',
    json={'message': '2+3等于几'},
    stream=True,
    headers={'Content-Type': 'application/json'},
    timeout=60
) as r:
    print(f'  HTTP Status: {r.status_code}')
    event = ''
    data = ''
    for line in r.iter_lines(decode_unicode=True):
        if not line:
            continue
        line = line.strip()
        if line.startswith('event:'):
            event = line[6:].strip()
        elif line.startswith('data:'):
            data = line[5:]
            if event and data:
                import json as j
                try:
                    obj = j.loads(data)
                    if event == 'final':
                        print(f'  [final] {obj.get("content", "")[:80]}')
                    elif event == 'done':
                        print(f'  [done] prompt={obj.get("prompt_tokens", "?")}, completion={obj.get("completion_tokens", "?")}')
                        print('\n=== SSE TEST PASSED ===')
                        exit(0)
                    else:
                        print(f'  [{event}] {j.dumps(obj, ensure_ascii=False)[:120]}')
                except Exception as e:
                    print(f'  [{event}] parse error: {e}')
                event = ''
                data = ''
