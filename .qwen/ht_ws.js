// Probe HTTP Toolkit WebSocket API
const ws = new WebSocket('http://127.0.0.1:8000/');
let count = 0;
ws.onopen = () => { console.log('OPEN'); };
ws.onmessage = (e) => {
  const s = String(e.data);
  console.log('MSG[' + count + ']:', s.slice(0, 400));
  count++;
  if (count >= 8) { ws.close(); process.exit(0); }
};
ws.onerror = (e) => { console.log('ERR', e.message || e); process.exit(1); };
ws.onclose = (e) => { console.log('CLOSE', e.code, e.reason); process.exit(0); };
setTimeout(() => { console.log('TIMEOUT'); process.exit(count > 0 ? 0 : 2); }, 8000);