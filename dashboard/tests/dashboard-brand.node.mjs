import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { JSDOM } from 'jsdom';
import React, { act } from 'react';
import { createRoot } from 'react-dom/client';

const source = readFileSync(new URL('../src/pages/Dashboard.jsx', import.meta.url), 'utf8');
test('Dashboard uses a dedicated Home brand and existing default route', async () => {
  assert.match(source, /import DashboardBrand from ['"]@\/components\/DashboardBrand\.js['"]/);
  assert.match(source, /<DashboardBrand\s+[^>]*onHome=\{\(\)\s*=>\s*setTab\(['"]contracts['"]\)\}/);
});

test('brand keeps visible title and activates Home without submitting a form', async () => {
  const { default: DashboardBrand } = await import('../src/components/DashboardBrand.js');
  const dom = new JSDOM('<!doctype html><div id="root"></div>');
  globalThis.window = dom.window;
  globalThis.document = dom.window.document;
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  const root = createRoot(document.getElementById('root'));
  let count = 0;
  try {
    await act(async () => root.render(React.createElement(DashboardBrand, { brandMark: '/icon.png', brandCopyClass: 'brandCopy', onHome: () => { count++; } })));
    const button = document.querySelector('button[data-prii-home]');
    assert.ok(button);
    assert.equal(button.type, 'button');
    assert.equal(button.getAttribute('aria-label'), 'Home');
    assert.equal(button.querySelector('img').getAttribute('alt'), '');
    assert.equal(document.querySelector('h1').textContent, 'MoneySweep');
    assert.equal(count, 0);
    await act(async () => button.click());
    assert.equal(count, 1);
  } finally {
    await act(async () => root.unmount());
    dom.window.close();
    delete globalThis.window;
    delete globalThis.document;
    delete globalThis.IS_REACT_ACT_ENVIRONMENT;
  }
});
