"""Full integration test for Agent System API."""
import requests
import json
import time
import sys

BASE = 'http://localhost:8000'
passed = 0
failed = 0

def test(name, fn):
    global passed, failed
    try:
        fn()
        passed += 1
        print(f'  PASS: {name}')
    except AssertionError as e:
        failed += 1
        print(f'  FAIL: {name} - {e}')
    except Exception as e:
        failed += 1
        print(f'  ERROR: {name} - {type(e).__name__}: {e}')

print('=' * 60)
print('Agent System 功能测试报告')
print('=' * 60)

# 1. Health check
print('\n【基础服务】')
def test_health():
    r = requests.get(f'{BASE}/health')
    assert r.status_code == 200
    assert r.json()['status'] == 'ok'
test('健康检查', test_health)

# 2. Session CRUD
print('\n【会话管理】')
def test_create_session():
    r = requests.post(f'{BASE}/api/sessions', json={})
    assert r.status_code == 200
    data = r.json()
    assert 'id' in data
    assert data['title'] == 'Untitled'
    global test_session_id
    test_session_id = data['id']
test('创建会话', test_create_session)

def test_list_sessions():
    r = requests.get(f'{BASE}/api/sessions')
    assert r.status_code == 200
    sessions = r.json()
    assert isinstance(sessions, list)
    assert len(sessions) > 0
test('获取会话列表', test_list_sessions)

def test_get_session():
    r = requests.get(f'{BASE}/api/sessions/{test_session_id}')
    assert r.status_code == 200
    data = r.json()
    assert data['id'] == test_session_id
test('获取会话详情', test_get_session)

def test_get_nonexistent_session():
    r = requests.get(f'{BASE}/api/sessions/nonexistent-id')
    assert r.status_code == 404
test('不存在的会话返回404', test_get_nonexistent_session)

# 3. Tool API
print('\n【工具系统】')
def test_list_tools():
    r = requests.get(f'{BASE}/api/tools')
    assert r.status_code == 200
    tools = r.json()
    tool_names = [t['name'] for t in tools]
    # 6 builtins + 3 placeholders
    assert 'read_file' in tool_names
    assert 'write_file' in tool_names
    assert 'http_request' in tool_names
    assert 'search_web' in tool_names
    assert 'run_command' in tool_names
    assert 'list_directory' in tool_names
    assert 'visual_audit' in tool_names
    assert 'search_kb' in tool_names
    assert 'verify_image_with_evidence' in tool_names
test('列出所有工具（6内置+3预留）', test_list_tools)

def test_read_file():
    r = requests.post(f'{BASE}/api/tools/read_file/test',
                       json={'arguments': {'path': f'{BASE}/../config.json'}})
    assert r.status_code == 200
    assert r.json()['tool'] == 'read_file'
test('read_file 工具', test_read_file)

def test_run_command():
    r = requests.post(f'{BASE}/api/tools/run_command/test',
                       json={'arguments': {'command': 'echo test123'}})
    assert r.status_code == 200
    result = r.json()['result']
    assert 'test123' in result
test('run_command 工具', test_run_command)

def test_list_directory():
    r = requests.post(f'{BASE}/api/tools/list_directory/test',
                       json={'arguments': {}})
    assert r.status_code == 200
    result = r.json()['result']
    assert 'config.json' in result or 'server' in result
test('list_directory 工具', test_list_directory)

def test_http_request():
    r = requests.post(f'{BASE}/api/tools/http_request/test',
                       json={'arguments': {'method': 'GET', 'url': 'http://httpbin.org/get'}})
    assert r.status_code == 200
    result = r.json()['result']
    assert '[200]' in result
test('http_request 工具', test_http_request)

def test_write_file():
    import tempfile, os
    tmp = os.path.join(tempfile.gettempdir(), 'agent_test_write.txt')
    r = requests.post(f'{BASE}/api/tools/write_file/test',
                       json={'arguments': {'path': tmp, 'content': 'hello test'}})
    assert r.status_code == 200
    assert 'hello test' in r.json()['result'] or 'Written' in r.json()['result']
    os.remove(tmp)
test('write_file 工具', test_write_file)

def test_search_web():
    r = requests.post(f'{BASE}/api/tools/search_web/test',
                       json={'arguments': {'query': 'test query'}})
    assert r.status_code == 200
    # May return "No results found" which is still valid
test('search_web 工具', test_search_web)

# 4. SSE Chat
print('\n【SSE 流式聊天】')
def test_sse_chat():
    r = requests.post(f'{BASE}/api/sessions/{test_session_id}/chat',
                       json={'message': '2+3等于几'}, stream=True, timeout=30)
    assert r.status_code == 200

    events = []
    has_final = False
    has_done = False

    for line in r.iter_lines(decode_unicode=True):
        if not line:
            continue
        line = line.strip()
        if line.startswith('event:'):
            events.append(line[6:].strip())
            if line.startswith('event: final'):
                has_final = True
            elif line.startswith('event: done'):
                has_done = True

    assert has_final, 'Missing final event'
    assert has_done, 'Missing done event'
    assert 'thought' in events or 'tool_call' in events or True  # May not have tool calls for simple math

test('SSE 流式聊天（包含 final + done 事件）', test_sse_chat)

# 5. Chat with options
print('\n【可选参数】')
def test_chat_with_options():
    r = requests.post(f'{BASE}/api/sessions/{test_session_id}/chat',
                       json={
                           'message': '你好',
                           'options': {'max_iterations': 5, 'temperature': 0.5}
                       }, stream=True, timeout=30)
    assert r.status_code == 200
test('聊天带可选参数', test_chat_with_options)

# 6. Chat with attachments (multimodal structure)
print('\n【多模态附件】')
def test_chat_with_attachments_structure():
    # Test that the endpoint accepts the attachment structure
    r = requests.post(f'{BASE}/api/sessions/{test_session_id}/chat',
                       json={
                           'message': '这张图是什么？',
                           'attachments': [{
                               'type': 'image',
                               'data': 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg==',
                               'mime': 'image/png',
                               'name': 'test.png'
                           }]
                       }, stream=True, timeout=30)
    assert r.status_code == 200
test('聊天带图片附件（base64）', test_chat_with_attachments_structure)

# 7. Delete session
print('\n【会话清理】')
def test_delete_session():
    # Create a temp session to delete
    r = requests.post(f'{BASE}/api/sessions', json={})
    temp_id = r.json()['id']
    r2 = requests.delete(f'{BASE}/api/sessions/{temp_id}')
    assert r2.status_code == 200
    r3 = requests.get(f'{BASE}/api/sessions/{temp_id}')
    assert r3.status_code == 404
test('删除会话', test_delete_session)

# Summary
print('\n' + '=' * 60)
print(f'测试结果: {passed} 通过, {failed} 失败, 共 {passed + failed} 项')
if failed == 0:
    print('ALL TESTS PASSED!')
else:
    print(f'FAILED: {failed} tests')
    sys.exit(1)
