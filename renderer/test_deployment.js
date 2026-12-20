#!/usr/bin/env node
// Real container smoke test: Chromium -> JPEG -> WebSocket -> injected touch.
// Local fixture only, no Homey or board state changes.
'use strict';
const assert = require('node:assert/strict');
const http = require('node:http');
const {spawn} = require('node:child_process');
const WebSocket = require('ws');
let renderer, ws;
let clicked = false;
const server = http.createServer((req, res) => {
  if (req.url === '/clicked') { clicked = true; res.end('ok'); return; }
  res.setHeader('content-type', 'text/html');
  res.end('<html><title>p4browser install smoke</title><body style="background:#152535"><button style="position:absolute;left:100px;top:50px;width:300px;height:150px" onclick="fetch(\'/clicked\');this.textContent=\'clicked\'">Tap test</button></body></html>');
});
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
(async () => {
  await new Promise(resolve => server.listen(18880, '127.0.0.1', resolve));
  renderer = spawn(process.execPath, ['/app/renderer.js', '--port', '19100'], {
    env: {...process.env, PIN_URL: 'http://127.0.0.1:18880/', RENDERER_CONTROL_PORT: '15052'},
    stdio: ['ignore', 'inherit', 'inherit'],
  });
  let frameCount = 0;
  for (let n = 0; n < 30; n++) {
    try {
      ws = new WebSocket('ws://127.0.0.1:19100');
      await new Promise((resolve, reject) => { ws.once('open', resolve); ws.once('error', reject); });
      break;
    } catch (e) { await pause(200); }
  }
  assert(ws && ws.readyState === WebSocket.OPEN, 'renderer WebSocket did not start');
  ws.on('message', data => {
    const msg = JSON.parse(data);
    if (msg.type === 'frame') {
      const jpeg = Buffer.from(msg.jpeg, 'base64');
      assert.equal(jpeg.readUInt16BE(0), 0xffd8, 'frame must contain a real JPEG');
      assert(jpeg.length > 1000);
      frameCount++;
    }
  });
  ws.send(JSON.stringify({type: 'connect', url: 'http://ignored.invalid/', width:1280, height:800, fps:8, quality:70}));
  for (let n = 0; n < 150 && frameCount === 0; n++) await pause(200);
  assert(frameCount > 0, 'Chromium did not deliver a JPEG');
  ws.send(JSON.stringify({type:'input', kind:'down', x:200, y:100, button:'left'}));
  await pause(150);
  ws.send(JSON.stringify({type:'input', kind:'up', x:200, y:100, button:'left'}));
  for (let n = 0; n < 40 && !clicked; n++) await pause(100);
  assert(clicked, 'touch did not reach the rendered page');
  const status = await fetch('http://127.0.0.1:15052/status').then(res => res.json());
  console.log('DEPLOYMENT SMOKE PASS:', JSON.stringify({frames:frameCount, injectedTouch:clicked, status}));
})().then(() => finish(0), error => { console.error(error); finish(1); });
function finish(code) {
  if (ws) ws.terminate();
  if (renderer) renderer.kill('SIGTERM');
  server.close();
  setTimeout(() => process.exit(code), 300);
}
setTimeout(() => { console.error('smoke test timeout'); finish(1); }, 45000).unref();
