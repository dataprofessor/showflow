// CI-only second opinion on a disposable editor. No input, navigation or page content.
import {readFile} from 'node:fs/promises';
import {setTimeout as wait} from 'node:timers/promises';

async function probe(port) {
  const targets = await fetch('http://127.0.0.1:' + port + '/json/list', {
    signal: AbortSignal.timeout(3000), redirect: 'error'
  }).then(r => r.json());
  const target = targets.find(t => t.type === 'page' && t.url.startsWith('vscode-file://vscode-app/'));
  if (!target || !/^[A-Za-z0-9-]+$/.test(target.id)) return 'no workbench target';
  return new Promise(resolve => {
    const ws = new WebSocket('ws://127.0.0.1:' + port + '/devtools/page/' + target.id);
    const finish = status => { clearTimeout(timer); resolve(status); ws.close(); };
    const timer = setTimeout(() => finish('renderer timeout'), 4000);
    ws.onopen = () => ws.send(JSON.stringify({
      id: 1, method: 'Runtime.evaluate', params: {
        expression: 'document.visibilityState', returnByValue: true, timeout: 2500
      }
    }));
    ws.onmessage = ({data}) => {
      const result = JSON.parse(data);
      if (result.id === 1) finish(result.result?.result?.value ?? 'evaluation failed');
    };
    ws.onerror = () => finish('connection error');
  });
}

for (let n = 0; n < 10; n++) {
  await wait(8000);
  try {
    const port = Number(await readFile(process.argv[2], 'utf8'));
    if (Number.isInteger(port) && port > 0 && port <= 65535) {
      console.log('Node CDP probe:', await probe(port));
    }
  } catch (error) {
    if (error.code !== 'ENOENT') console.log('Node CDP probe:', error.name);
  }
}
