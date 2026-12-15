// Private Chromium process, driven over anonymous pipes. No profile reuse or listening port.
const { spawn } = require('node:child_process');
const { readFileSync, writeFileSync } = require('node:fs');
const path = require('node:path');
const { StringDecoder } = require('node:string_decoder');

const [executable, output] = process.argv.slice(2);
const view = JSON.parse(readFileSync(0, 'utf8'));
const target = new URL(view.url);
const browser = spawn(executable, [
  '--headless', '--remote-debugging-pipe', '--disable-background-networking',
  '--disable-extensions', '--no-first-run', '--disable-sync', '--no-default-browser-check',
  '--user-data-dir=' + path.join(path.dirname(output), 'profile'), 'about:blank',
], { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'], windowsHide: true });

let sequence = 0;
const pending = new Map();
function call(method, params = {}, sessionId) {
  return new Promise((resolve, reject) => {
    const id = ++sequence;
    pending.set(id, { resolve, reject });
    browser.stdio[3].write(JSON.stringify({ id, sessionId, method, params }) + '\0');
  });
}

const decoder = new StringDecoder('utf8');
let buffer = '';
let badPage = false;
browser.stdio[4].on('data', chunk => {
  const messages = (buffer + decoder.write(chunk)).split('\0');
  buffer = messages.pop();
  for (const message of messages) {
    const { id, result, error, method, params, sessionId } = JSON.parse(message);
    if (pending.has(id)) {
      const task = pending.get(id);
      pending.delete(id);
      if (error) task.reject(new Error('Browser command failed'));
      else task.resolve(result);
    } else if (method === 'Fetch.requestPaused') {
      const { request, requestId, resourceType } = params;
      const url = new URL(request.url);
      const allowed = url.origin === target.origin && ['GET', 'HEAD'].includes(request.method)
        && (resourceType !== 'Document' || url.href === target.href);
      if (!allowed && resourceType === 'Document') badPage = true;
      const action = allowed ? call('Fetch.continueRequest', { requestId }, sessionId)
        : call('Fetch.failRequest', { requestId, errorReason: 'BlockedByClient' }, sessionId);
      action.catch(() => { badPage = true; });
    } else if (method === 'Network.responseReceived' && params.type === 'Document') {
      if (params.response.status >= 400 || params.response.url !== target.href) badPage = true;
    }
  }
});

// Runs inside the fresh browser. Capture only the requested, fully visible region.
async function region({ url, selector }) {
  const tick = () => new Promise(resolve => setTimeout(resolve, 80));
  for (let attempt = 0; attempt < 55; attempt++) {
    if (location.href !== new URL(url).href || document.readyState !== 'complete') {
      await tick();
      continue;
    }
    const matches = document.querySelectorAll(selector);
    const item = matches[0];
    if (matches.length !== 1 || !item.getClientRects().length || item.closest('[aria-busy=true]')) {
      await tick();
      continue;
    }
    item.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'instant' });
    await document.fonts.ready;
    await tick();
    if (!item.isConnected || [...item.querySelectorAll('img')].some(img => !img.complete)) continue;
    if (location.href !== new URL(url).href || document.querySelector(
      'input[type=password],input[autocomplete=one-time-code],input[autocomplete^="cc-"]'
    )) return null;
    if (item.matches('[aria-busy=true]') || item.querySelector('[aria-busy=true]')) continue;
    const { left, top, width, height } = item.getBoundingClientRect();
    if (left < 0 || top < 0 || width < 1 || height < 1 ||
        left + width > innerWidth || top + height > innerHeight ||
        !item.contains(document.elementFromPoint(left + width / 2, top + height / 2))) return null;
    return { x: left + scrollX, y: top + scrollY, width, height, scale: 1 };
  }
  return null;
}

async function capture() {
  const { targetId } = await call('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await call('Target.attachToTarget', { targetId, flatten: true });
  const page = (method, params) => call(method, params, sessionId);
  await page('Network.enable');
  await page('Fetch.enable');
  await page('Emulation.setDeviceMetricsOverride', {
    width: view.width, height: view.height, deviceScaleFactor: 1, mobile: false,
  });
  const nav = await page('Page.navigate', { url: target.href });
  if (nav.errorText || badPage) throw new Error('Navigation failed');
  const { result } = await page('Runtime.evaluate', {
    expression: '(' + region.toString() + ')(' + JSON.stringify(view) + ')',
    awaitPromise: true, returnByValue: true,
  });
  if (badPage || !result.value) throw new Error('View unavailable');
  const { data } = await page('Page.captureScreenshot', { format: 'png', clip: result.value });
  if (!badPage) writeFileSync(output, Buffer.from(data, 'base64'), { mode: 0o600 });
}

const timeout = setTimeout(() => browser.kill(), 8000);
browser.once('close', () => clearTimeout(timeout));
capture().catch(() => { process.exitCode = 1; }).finally(() => {
  call('Browser.close').catch(() => browser.kill());
});
