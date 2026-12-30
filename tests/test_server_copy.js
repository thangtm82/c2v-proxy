// Exercise Clipboard API, legacy HTTP fallback and manual fallback without a browser.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('frontend/server.js', 'utf8');
const fn = source.slice(source.indexOf('async function copyText('), source.indexOf('async function refresh('));
async function check(secure, clipboard, legacy, expected) {
  let notice, modal = false, clipboardValue;
  const field = {style:{}, select(){}, setSelectionRange(){}, remove(){}};
  const manual = {value:'', select(){}};
  const context = {window:{isSecureContext:secure}, navigator:clipboard ? {clipboard:{writeText:async value=>{clipboardValue=value;}}} : {},
    document:{createElement:()=>field, body:{append(){}}, execCommand:()=>legacy},
    $:id=>id==='copy-value'?manual:{showModal(){modal=true;}},
    say:msg=>notice=msg};
  vm.createContext(context);
  vm.runInContext(fn, context);
  await context.copyText('http://user:pass@192.0.2.1:40001','HTTP');
  assert.equal(modal,expected==='manual');
  if(expected==='clipboard')assert.equal(clipboardValue,'http://user:pass@192.0.2.1:40001');
  if(expected==='manual')assert.equal(manual.value,'http://user:pass@192.0.2.1:40001');
  assert.match(notice,expected==='manual'?/thủ công/:/Đã sao chép/);
}
(async()=>{await check(true,true,false,'clipboard');await check(false,false,true,'legacy');await check(false,false,false,'manual');console.log('3 clipboard tests passed');})().catch(e=>{console.error(e);process.exitCode=1;});
