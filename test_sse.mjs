// Test SSE streaming via fetch (Node.js)
import fetch from 'node-fetch';

async function main() {
  // Step 1: Create session
  console.log('Step 1: Creating session...');
  const createRes = await fetch('http://localhost:8000/api/sessions', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({})
  });
  const session = await createRes.json();
  console.log(`  Created session: ${session.id}`);

  // Step 2: Chat via SSE
  console.log(`Step 2: Sending chat to /sessions/${session.id}/chat...`);
  const chatRes = await fetch(`http://localhost:8000/api/sessions/${session.id}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message: '2+3等于几' })
  });

  console.log(`  HTTP Status: ${chatRes.status}`);

  // Step 3: Read SSE events
  console.log('Step 3: Reading SSE events...');
  const reader = chatRes.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let event = '';
  let data = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      if (line.startsWith('event: ')) {
        event = line.slice(7).trim();
      } else if (line.startsWith('data: ')) {
        data = line.slice(6);
        if (event && data) {
          try {
            const obj = JSON.parse(data);
            if (event === 'final') {
              console.log(`  [final] ${obj.content.substring(0, 80)}`);
            } else if (event === 'done') {
              console.log(`  [done] prompt=${obj.prompt_tokens}, completion=${obj.completion_tokens}`);
              console.log('\n=== SSE TEST PASSED ===');
              process.exit(0);
            } else {
              console.log(`  [${event}] ${JSON.stringify(obj).substring(0, 120)}`);
            }
          } catch (e) {
            console.log(`  [${event}] parse error: ${e.message}`);
          }
          event = '';
          data = '';
        }
      }
    }
  }
  console.log('Stream ended without done event');
}

main().catch(e => { console.error('Error:', e.message); process.exit(1); });
