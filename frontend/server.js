'use strict';
const $ = id => document.getElementById(id);
let key = '';
const say = msg => { $('notice').textContent = msg; };
async function api(path, method='GET', body) {
  const headers = {'X-API-Key':key};
  const options = {method, headers, cache:'no-store'};
  if (body instanceof FormData) options.body = body;
  else if (body !== undefined) { headers['Content-Type']='application/json'; options.body=JSON.stringify(body); }
  const res = await fetch(path, options);
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail||data));
  return data;
}
function option(select, value, label) { select.add(new Option(label,value)); }
async function configs() {
  const select = $('create').elements.vpn_config_id;
  select.replaceChildren();
  for (const c of await api('/api/configs')) option(select,c.id,c.name);
}
async function catalogProviders() {
  const select = $('catalog').elements.provider;
  select.replaceChildren();
  for (const p of await api('/api/catalog/providers')) option(select,p.id,p.label+' ('+p.server_count+')');
  await factories();
}
async function factories() {
  const {provider,factory} = $('catalog').elements;
  factory.replaceChildren();
  if (!provider.value) return;
  for (const f of await api('/api/catalog/'+encodeURIComponent(provider.value)+'/factories')) option(factory,f.factory_id,f.country_name+' — '+f.display_name);
}
async function loadDefaults() {
  const settings = await api('/api/settings');
  const form = $('defaults').elements;
  form.default_proxy_user.value = settings.default_proxy_user;
  form.default_proxy_pass.value = '';
  form.allow_lan.value = String(settings.allow_lan);
}
async function copyText(value, label) {
  if (navigator.clipboard && window.isSecureContext) {
    try { await navigator.clipboard.writeText(value); say('Đã sao chép '+label); return; } catch (_) {}
  }
  const field = document.createElement('textarea');
  field.value = value; field.readOnly = true;
  field.style.position = 'fixed'; field.style.opacity = '0';
  document.body.append(field); field.select(); field.setSelectionRange(0, value.length);
  let copied = false;
  try { copied = document.execCommand('copy'); } catch (_) {}
  finally { field.remove(); }
  if (copied) { say('Đã sao chép '+label); return; }
  $('copy-value').value = value; $('copy-dialog').showModal();
  $('copy-value').select(); say('Hãy sao chép '+label+' thủ công.');
}
async function refresh() {
  const list = await api('/api/proxies');
  $('rows').replaceChildren(); $('count').textContent='('+list.length+')';
  for (const p of list) {
    const tr=document.createElement('tr');
    const cell=(s)=>{const td=tr.insertCell();td.textContent=s;return td;};
    const name=cell(p.name);const sub=document.createElement('small');sub.textContent=p.vpn_provider_label+' · '+p.mode;name.append(sub);
    const status=cell(p.status);
    if(p.error_message){const err=document.createElement('small');err.textContent=p.error_message;status.append(err);}
    cell(p.lan_address);cell(p.http_lan_address);cell(p.public_ip||'—');
    const actions=tr.insertCell();
    for(const [action,label] of [['start','Start'],['stop','Stop'],['restart','Restart'],['check-ip','Check IP'],['rotate','Rotate'],['delete','Xóa']]){
      if(action==='rotate'&&p.mode!=='rotate')continue;
      const button=document.createElement('button');button.textContent=label;button.type='button';
      button.onclick=()=>perform(button,async()=>{
        if(action==='delete'){if(!confirm('Xóa proxy '+p.name+'?'))return;await api('/api/proxies/'+p.id,'DELETE');}
        else await api('/api/proxies/'+p.id+'/'+action,'POST');
        await refresh();say('Đã thực hiện '+label);
      });
      actions.append(button);
    }
    for (const [label,value] of [['HTTP',p.http_proxy_url],['SOCKS5',p.proxy_url]]) {
      const copy=document.createElement('button');copy.textContent='Copy '+label;copy.type='button';
      copy.onclick=()=>perform(copy,()=>copyText(value,label)); actions.append(copy);
    }
    const edit=document.createElement('button');edit.textContent='Sửa';edit.type='button';
    edit.onclick=()=>{const f=$('proxy-edit').elements;f.id.value=p.id;
      f.proxy_username.value=p.proxy_username;f.proxy_password.value='';
      f.allow_lan.value=String(p.allow_lan);$('edit-notice').textContent='';$('proxy-dialog').showModal();};
    actions.append(edit);$('rows').append(tr);
  }
}
async function perform(button,fn) {
  button.disabled=true;
  try { await fn(); } catch(e) { say(e.message); if ($('proxy-dialog').open) $('edit-notice').textContent=e.message; }
  finally { button.disabled=false; }
}
function submit(id,fn){$(id).addEventListener('submit',e=>{e.preventDefault();perform(e.submitter,()=>fn(e.target));});}
submit('connect',async()=>{key=$('key').value;$('workspace').hidden=true;await configs();await catalogProviders();await loadDefaults();await refresh();$('workspace').hidden=false;$('key').value='';say('Đã kết nối. API key chỉ giữ trong phiên trang.');});
submit('upload',async f=>{await api('/api/configs/import','POST',new FormData(f));f.reset();await configs();say('Đã import cấu hình.');});
submit('create',async f=>{const d=Object.fromEntries(new FormData(f));d.vpn_config_id=Number(d.vpn_config_id);d.rotate_interval_seconds=Number(d.rotate_interval_seconds);if(d.vpn_provider!=='custom'){delete d.vpn_username;delete d.vpn_password;}for(const field of ['proxy_username','proxy_password'])if(!d[field])delete d[field];if(d.allow_lan==='')delete d.allow_lan;else d.allow_lan=d.allow_lan==='true';await api('/api/proxies','POST',d);f.elements.vpn_password.value='';f.elements.proxy_password.value='';await refresh();say('Đã tạo proxy.');});
$('create').elements.vpn_provider.onchange=()=>{$('custom').hidden=$('create').elements.vpn_provider.value!=='custom';};
submit('credentials',async f=>{const d=Object.fromEntries(new FormData(f));await api('/api/settings','PATCH',{[d.provider+'vpn_username']:d.username,[d.provider+'vpn_password']:d.password});f.elements.password.value='';say('Đã lưu VPN credentials.');});
$('catalog').elements.provider.onchange=()=>factories().catch(e=>say(e.message));
submit('catalog',async f=>{const {provider,factory,start}=f.elements;await api('/api/catalog/create','POST',{provider:provider.value,factories:[...factory.selectedOptions].map(o=>({factory_id:o.value})),unique_auth:false,auto_start:start.checked,async_start:start.checked});await configs();await refresh();say('Đã tạo từ catalog.');});
$('refresh').onclick=()=>perform($('refresh'),async()=>{await api('/api/proxies/sync-status','POST');await refresh();say('Đã làm mới.');});

submit('defaults',async f=>{const d=Object.fromEntries(new FormData(f));
  if(!d.default_proxy_pass)delete d.default_proxy_pass;
  d.allow_lan=d.allow_lan==='true';await api('/api/settings','PATCH',d);
  await loadDefaults();say('Đã lưu mặc định cho proxy tạo sau. Proxy cũ không thay đổi.');});
submit('proxy-edit',async f=>{const d=Object.fromEntries(new FormData(f));const id=d.id;delete d.id;
  if(!d.proxy_password)delete d.proxy_password;d.allow_lan=d.allow_lan==='true';
  await api('/api/proxies/'+encodeURIComponent(id),'PATCH',d);
  $('proxy-dialog').close();f.elements.proxy_password.value='';await refresh();say('Đã lưu cấu hình proxy.');});
$('edit-cancel').onclick=()=>{$('proxy-edit').elements.proxy_password.value='';$('proxy-dialog').close();};
$('copy-close').onclick=()=>$('copy-dialog').close();
$('copy-dialog').addEventListener('close',()=>$('copy-value').value='');
$('proxy-dialog').addEventListener('close',()=>$('proxy-edit').elements.proxy_password.value='');
