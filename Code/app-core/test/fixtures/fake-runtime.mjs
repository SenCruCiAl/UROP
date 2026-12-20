// Stand-in for the Unity player speaking protocol 1. Usage: node fake-runtime.mjs <mode> -sf-ipc-port <port>
// Modes:
//   complete     ready, running, one event, one checkpoint, then ended{completed} (summary echoes resumeFrom)
//   crash        ready, running, checkpoint{step:3}, then exit(3) without ended
//   hang         heartbeats a few times, then stops heartbeating but stays alive
//   interactive  heartbeats until told: pause -> state paused, resume -> state running, terminate -> ended{aborted}
//   stubborn     like interactive but ignores terminate (to test kill after grace)
//   slowload     silent for 700 ms after welcome, then like complete
//   badtoken     sends hello with a wrong token
import net from 'node:net';

const mode = process.argv[2];
const port = Number(process.argv[process.argv.indexOf('-sf-ipc-port') + 1]);
const token = process.env.SURGIFLOW_IPC_TOKEN;
const hbMs = Number(process.env.FAKE_HB_MS ?? 50);
let seq = 0;
const sock = net.connect(port, '127.0.0.1');
const send = (type, f = {}) => sock.write(JSON.stringify({ type, seq: seq++, ...f }) + '\n');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let hb = null;
const startHb = () => { hb = setInterval(() => send('heartbeat'), hbMs); };

sock.on('connect', () => send('hello', { token: mode === 'badtoken' ? '00'.repeat(32) : token, protocol: 1, runtimeVersion: '0.9.0' }));
sock.on('error', () => process.exit(9));
sock.on('close', () => process.exit(0));

let buf = '';
sock.on('data', async (d) => {
  buf += d;
  let i;
  while ((i = buf.indexOf('\n')) !== -1) {
    const frame = JSON.parse(buf.slice(0, i));
    buf = buf.slice(i + 1);
    await onFrame(frame);
  }
});

async function onFrame(f) {
  if (f.type === 'welcome') {
    if (mode === 'slowload') await sleep(700);
    startHb();
    send('ready', { simulationId: f.simulation.id, version: f.simulation.version });
    send('state', { phase: 'running', elapsedMs: 0 });
    if (mode === 'complete' || mode === 'slowload') {
      send('event', { t: 10, name: 'step.done', data: { step: 1 } });
      send('checkpoint', { state: { step: 1 } });
      await sleep(30);
      send('ended', { status: 'completed', summary: { resumedFrom: f.resumeFrom, sessionId: f.sessionId } });
      await sleep(20);
      process.exit(0);
    } else if (mode === 'crash') {
      send('checkpoint', { state: { step: 3 } });
      await sleep(50);
      process.exit(3);
    } else if (mode === 'hang') {
      await sleep(hbMs * 3);
      clearInterval(hb); // alive but silent
    }
  } else if (f.type === 'pause') {
    send('state', { phase: 'paused', elapsedMs: 100 });
  } else if (f.type === 'resume') {
    send('state', { phase: 'running', elapsedMs: 100 });
  } else if (f.type === 'terminate' && mode !== 'stubborn') {
    send('state', { phase: 'ending', elapsedMs: 100 });
    send('ended', { status: 'aborted', summary: { reason: f.reason } });
    await sleep(20);
    process.exit(0);
  }
}

setTimeout(() => process.exit(8), 20_000).unref?.(); // never outlive the test run
