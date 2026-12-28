import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {test} from 'node:test';
test('window title uses the public app name, not the repository slug',()=>{
  const html=readFileSync(new URL('../index.html',import.meta.url),'utf8');
  assert.equal(html.match(/<title>([^<]+)<\/title>/)?.[1],'MoneySweep');
});
