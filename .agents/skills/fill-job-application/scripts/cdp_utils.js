/**
 * CDP Utilities for React-Protected Form Filling
 *
 * Reusable Chrome DevTools Protocol helpers for interacting with forms
 * that block standard Playwright MCP tools (e.g., Indeed SmartApply).
 *
 * Usage:
 *   const cdp = require('./cdp_utils');
 *   const ws = await cdp.connect('smartapply.indeed.com');
 *   const form = await cdp.inspectForm(ws);
 *   await cdp.fillTextField(ws, 'text-question-input-_r_l_', '8');
 *   await cdp.clickRadio(ws, 'single-select-question-_r_e_-3');
 *   await cdp.clickContinue(ws);
 *   ws.close();
 */

const http = require('http');

const CDP_PORT = process.env.CDP_PORT || 9222;

// ─── Target Discovery ────────────────────────────────────────────────

/**
 * List all Chrome DevTools targets (tabs/pages).
 * Requires Chrome launched with --remote-debugging-port.
 */
async function getTargets() {
  return new Promise((resolve, reject) => {
    http.get(`http://127.0.0.1:${CDP_PORT}/json`, (res) => {
      let data = '';
      res.on('data', chunk => data += chunk);
      res.on('end', () => resolve(JSON.parse(data)));
    }).on('error', reject);
  });
}

/**
 * Find a target whose URL contains the given substring.
 * Excludes child frames (parentId set) by default.
 */
async function findTarget(urlSubstring) {
  const targets = await getTargets();
  const target = targets.find(
    t => t.url && t.url.includes(urlSubstring) && !t.parentId
  );
  if (!target) {
    throw new Error(`No target found matching URL: ${urlSubstring}`);
  }
  return target;
}

// ─── WebSocket / CDP Transport ───────────────────────────────────────

/**
 * Send a single CDP command over an open WebSocket and await the result.
 */
async function sendCDP(ws, method, params = {}, timeoutMs = 10000) {
  return new Promise((resolve, reject) => {
    const id = Math.floor(Math.random() * 100000);
    const timer = setTimeout(() => {
      ws.removeEventListener('message', handler);
      reject(new Error(`sendCDP timed out after ${timeoutMs}ms for ${method}`));
    }, timeoutMs);
    const handler = (event) => {
      try {
        const raw = typeof event.data === 'string' ? event.data : event.data.toString();
        const msg = JSON.parse(raw);
        if (msg.id === id) {
          clearTimeout(timer);
          ws.removeEventListener('message', handler);
          if (msg.error) reject(msg.error);
          else resolve(msg.result);
        }
      } catch (err) {
        // ignore parse errors on unrelated messages
      }
    };
    ws.addEventListener('message', handler);
    ws.send(JSON.stringify({ id, method, params }));
  });
}

/**
 * Connect to a Chrome target by URL substring.
 * Returns an open WebSocket ready for sendCDP().
 */
async function connect(urlSubstring) {
  const target = await findTarget(urlSubstring);
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.onopen = resolve;
    ws.onerror = reject;
  });
  return ws;
}

// ─── React-Aware Form Helpers (injected via Runtime.evaluate) ────────

/**
 * Set a text input's value in a way that React's synthetic event system
 * recognises. Standard `.value = x` does NOT trigger React state updates.
 *
 * This works by:
 *   1. Setting .value directly
 *   2. Resetting React's internal _valueTracker so it sees a "change"
 *   3. Dispatching native 'input' and 'change' events with bubbling
 */
async function fillTextField(ws, inputId, value) {
  const escaped = JSON.stringify(value);
  const res = await sendCDP(ws, 'Runtime.evaluate', {
    expression: `(() => {
      const input = document.getElementById(${JSON.stringify(inputId)});
      if (!input) return JSON.stringify({ ok: false, error: 'not found' });
      const lastValue = input.value;
      input.value = ${escaped};
      const tracker = input._valueTracker;
      if (tracker) tracker.setValue(lastValue);
      input.dispatchEvent(new Event('input', { bubbles: true }));
      input.dispatchEvent(new Event('change', { bubbles: true }));
      return JSON.stringify({ ok: true, value: input.value });
    })()`,
    returnByValue: true
  });
  return JSON.parse(res.result.value);
}

/**
 * Fill a textarea (e.g. cover letter) using the same React-aware technique.
 * Selector can be an ID or a CSS selector string.
 */
async function fillTextarea(ws, selector, value) {
  const escaped = JSON.stringify(value);
  const selectorEscaped = JSON.stringify(selector);
  const res = await sendCDP(ws, 'Runtime.evaluate', {
    expression: `(() => {
      let el = document.getElementById(${selectorEscaped});
      if (!el) el = document.querySelector(${selectorEscaped});
      if (!el) return JSON.stringify({ ok: false, error: 'not found' });
      el.scrollIntoView({ block: 'center' });
      el.focus();
      const lastValue = el.value;
      const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')?.set;
      if (setter) {
        setter.call(el, ${escaped});
      } else {
        el.value = ${escaped};
      }
      const tracker = el._valueTracker;
      if (tracker) tracker.setValue(lastValue);
      el.dispatchEvent(new Event('input', { bubbles: true, composed: true }));
      el.dispatchEvent(new Event('change', { bubbles: true, composed: true }));
      el.dispatchEvent(new Event('blur', { bubbles: true, composed: true }));
      return JSON.stringify({ ok: true, length: el.value.length });
    })()`,
    returnByValue: true
  });
  return JSON.parse(res.result.value);
}

/**
 * Click a radio button or checkbox by clicking its associated <label>.
 * Falls back to clicking the input directly if no label is found.
 */
async function clickRadio(ws, inputId) {
  const res = await sendCDP(ws, 'Runtime.evaluate', {
    expression: `(() => {
      const label = document.querySelector('label[for="${inputId}"]');
      if (label) {
        label.scrollIntoView();
        label.click();
        return JSON.stringify({ ok: true, method: 'label' });
      }
      const input = document.getElementById('${inputId}');
      if (input) {
        input.scrollIntoView();
        input.click();
        return JSON.stringify({ ok: true, method: 'direct' });
      }
      return JSON.stringify({ ok: false, error: 'not found' });
    })()`,
    returnByValue: true
  });
  return JSON.parse(res.result.value);
}

// ─── Form Inspection ─────────────────────────────────────────────────

/**
 * Inspect all form elements on the current page.
 * Returns { title, url, inputs[], buttons[], bodySnippet }.
 */
async function inspectForm(ws) {
  const res = await sendCDP(ws, 'Runtime.evaluate', {
    expression: `(() => {
      const inputs = Array.from(document.querySelectorAll('input, select, textarea'))
        .filter(el => el.name !== 'g-recaptcha-response')
        .map(el => {
          const labelEl = el.id
            ? document.querySelector('label[for="' + el.id + '"]')
            : el.closest('label');
          const fieldset = el.closest('fieldset');
          const legend = fieldset ? fieldset.querySelector('legend') : null;
          return {
            tag: el.tagName.toLowerCase(),
            type: el.type,
            name: el.name,
            id: el.id,
            value: el.value,
            checked: el.checked,
            placeholder: el.placeholder,
            required: el.required || el.getAttribute('aria-required') === 'true',
            label: (labelEl ? labelEl.innerText.trim() : '')
                   || el.getAttribute('aria-label') || '',
            legendText: legend ? legend.innerText.trim() : '',
            options: el.tagName.toLowerCase() === 'select'
              ? Array.from(el.options).map(o => o.text.trim())
              : undefined
          };
        });

      const buttons = Array.from(
        document.querySelectorAll('button, a[role="button"], input[type="submit"]')
      ).map(b => ({
        text: (b.innerText || b.value || '').trim(),
        id: b.id,
        disabled: b.disabled
      }));

      return JSON.stringify({
        title: document.title,
        url: window.location.href,
        inputs,
        buttons,
        bodySnippet: document.body.innerText.slice(0, 2000)
      });
    })()`,
    returnByValue: true
  });
  return JSON.parse(res.result.value);
}

// ─── Navigation Helpers ──────────────────────────────────────────────

/**
 * Click the "Continue" / "Next" / "Save and continue" button.
 * NEVER clicks buttons whose text matches submit/apply patterns.
 */
async function clickContinue(ws) {
  const res = await sendCDP(ws, 'Runtime.evaluate', {
    expression: `(() => {
      const SUBMIT_PATTERNS = /submit|apply now|send application|complete application|confirm/i;
      const CONTINUE_PATTERNS = /^(continue|next|save and continue|next step)$/i;

      const buttons = Array.from(document.querySelectorAll('button'));
      const continueBtn = buttons.find(b => {
        const text = (b.innerText || '').trim();
        if (SUBMIT_PATTERNS.test(text)) return false;
        return CONTINUE_PATTERNS.test(text);
      });

      if (continueBtn) {
        continueBtn.scrollIntoView();
        continueBtn.click();
        return JSON.stringify({ ok: true, text: continueBtn.innerText.trim() });
      }
      return JSON.stringify({ ok: false, error: 'No safe Continue button found' });
    })()`,
    returnByValue: true
  });
  return JSON.parse(res.result.value);
}

/**
 * Get the current page state (URL, title, heading, body snippet).
 * Useful after navigation to detect which page/module we're on.
 */
async function getPageState(ws) {
  const res = await sendCDP(ws, 'Runtime.evaluate', {
    expression: `(() => JSON.stringify({
      title: document.title,
      url: window.location.href,
      h1: document.querySelector('h1')?.innerText,
      h2: document.querySelector('h2')?.innerText,
      bodySnippet: document.body.innerText.slice(0, 1000)
    }))()`,
    returnByValue: true
  });
  return JSON.parse(res.result.value);
}

/**
 * Wait for a specified number of milliseconds.
 */
function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

// ─── Exports ─────────────────────────────────────────────────────────

module.exports = {
  getTargets,
  findTarget,
  sendCDP,
  connect,
  fillTextField,
  fillTextarea,
  clickRadio,
  inspectForm,
  clickContinue,
  getPageState,
  sleep
};
