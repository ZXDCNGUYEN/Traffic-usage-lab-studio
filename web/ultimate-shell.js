'use strict';
(()=>{
  const dictionary=window.TrafficEnglish||{};
  const storageKey='traffic-language';
  let lang='vi';try{if(localStorage.getItem(storageKey)==='en')lang='en'}catch{}
  const textBindings=new Map(),attributeBindings=[];
  const patterns=window.TrafficEnglishPatterns||[];
  const lookup=t=>{if(Object.prototype.hasOwnProperty.call(dictionary,t))return dictionary[t];if(!t||t.length>400)return null;for(const [re,en] of patterns){if(re.test(t))return t.replace(re,en)}return null};
  const translate=t=>lang==='en'?(lookup(t)||t):t;
  window.TrafficTranslate=translate;
  let languageRevision=0;
  async function applyMessageKeys(){
    if(navigator.onLine===false)return;
    const revision=++languageRevision;
    const language=lang;
    try{
      const {loadMessages,applyMessages}=await import('./i18n/localize.js');
      const messages=await loadMessages(language);
      if(revision===languageRevision)applyMessages(document,messages);
    }catch{}
  }
  function collectText(node){
    const parent=node.parentElement;
    if(!parent||parent.closest('script,style,textarea,[contenteditable],[data-i18n],#reviews,.v3-banner,.leaflet-container'))return;
    const old=textBindings.get(node);if(old&&node.data===old.rendered)return;
    const original=node.data,key=original.trim(),en=lookup(key);
    if(!en){textBindings.delete(node);return}
    if(parent.tagName==='OPTION'&&!parent.hasAttribute('value'))parent.setAttribute('value',parent.value);
    const english=original.replace(key,()=>en);
    textBindings.set(node,{vi:original,en:english,rendered:original});
  }
  function scan(root){
    if(root.nodeType===Node.TEXT_NODE){collectText(root);return}
    if(root.nodeType!==Node.ELEMENT_NODE&&root.nodeType!==Node.DOCUMENT_NODE)return;
    const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);while(walker.nextNode())collectText(walker.currentNode);
  }
  const boundAttrs=new WeakMap();
  function attrs(root=document){const list=[...root.querySelectorAll('[aria-label],[placeholder],[alt],[title]')];if(root.nodeType===Node.ELEMENT_NODE&&root.matches('[aria-label],[placeholder],[alt],[title]'))list.unshift(root);for(const el of list)for(const attr of ['aria-label','placeholder','alt','title']){if(el.hasAttribute('data-i18n-'+attr))continue;const vi=el.getAttribute(attr);if(boundAttrs.get(el)?.has(attr))continue;const en=lookup(vi);if(en){attributeBindings.push({el,attr,vi,en});if(!boundAttrs.has(el))boundAttrs.set(el,new Set());boundAttrs.get(el).add(attr)}}}
  let select,originalTitle;
  function apply(){
    document.documentElement.lang=lang;
    for(const [node,b]of textBindings){if(!node.isConnected){textBindings.delete(node);continue}const next=b[lang];if(node.data!==next)node.data=next;b.rendered=next}
    for(let i=attributeBindings.length-1;i>=0;i--){const b=attributeBindings[i];if(!b.el.isConnected){attributeBindings.splice(i,1);boundAttrs.get(b.el)?.delete(b.attr);continue}if(b.el.getAttribute(b.attr)!==b[lang])b.el.setAttribute(b.attr,b[lang])}
    if(originalTitle)document.title=translate(originalTitle);
    if(select)select.value=lang;
  }
  let installEvent;window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();installEvent=e});
  document.addEventListener('DOMContentLoaded',()=>{
    const nav=document.querySelector('.header nav');
    if(nav){const a=document.createElement('a');a.href='./ultimate.html';a.textContent='Trung tâm phân tích';a.className='v3-header-link';nav.append(a)}
    const footer=document.querySelector('.footer-inner');if(footer){const v=document.createElement('span');v.textContent='Nguyên mẫu nghiên cứu';footer.append(v)}
    const header=document.querySelector('.header-inner');
    if(header){
      const tools=document.createElement('div');tools.className='v31-header-tools';
      const label=document.createElement('label');label.className='v31-language';label.setAttribute('aria-label','Ngôn ngữ');label.setAttribute('data-i18n-aria-label','shell.language');
      select=document.createElement('select');select.id='language-select';select.setAttribute('aria-label','Ngôn ngữ');select.setAttribute('data-i18n-aria-label','shell.language');
      select.add(new Option('Tiếng Việt (VI)','vi'));select.add(new Option('English (EN)','en'));label.append(select);tools.append(label);
      const theme=document.getElementById('theme-toggle');if(theme)tools.append(theme);header.append(tools);
      select.addEventListener('change',()=>{lang=select.value==='en'?'en':'vi';try{localStorage.setItem(storageKey,lang)}catch{}apply();applyMessageKeys()});
    }
    originalTitle=document.title;scan(document);attrs();apply();if(lang==='en')applyMessageKeys();
    const observer=new MutationObserver(records=>{let changed=false;for(const m of records){const el=m.target.nodeType===Node.TEXT_NODE?m.target.parentElement:m.target;if(!el||el.closest('script,style,.leaflet-container'))continue;if(m.type==='characterData'){collectText(m.target);changed=true}else for(const n of m.addedNodes){scan(n);if(n.nodeType===Node.ELEMENT_NODE)attrs(n);changed=true}}if(changed)apply()});
    observer.observe(document.body,{subtree:true,childList:true,characterData:true});
    fetch('./api/v3/status',{cache:'no-store'}).then(r=>r.ok?r.json():Promise.reject()).then(d=>{
      if(d.notice||d.maintenance){const div=document.createElement('div');div.className='v3-banner';div.setAttribute('role','status');const label=document.createElement('strong');label.textContent=d.maintenance?'Đang bảo trì:':'Thông báo:';const content=document.createElement('span');content.textContent=d.notice||'Một số thao tác tạm khóa.';div.append(label,content);document.querySelector('.header')?.after(div)}
      if(d.maintenance||d.notice){const label=document.querySelector('.v3-banner strong');if(label){const sync=()=>label.textContent=translate(d.maintenance?'Đang bảo trì:':'Thông báo:');sync();select?.addEventListener('change',sync)}}
      if(d.role==='admin'&&nav){const a=document.createElement('a');a.href='./system-admin.html';a.textContent='Quản trị hệ thống';nav.append(a)}
    }).catch(()=>{});
    const install=document.getElementById('install-app');if(install)install.onclick=async()=>{if(installEvent){await installEvent.prompt();installEvent=null}else document.getElementById('install-status').textContent='Dùng menu trình duyệt → Install app / Add to Home Screen nếu được hỗ trợ.'};
    if('serviceWorker'in navigator&&window.isSecureContext)navigator.serviceWorker.register('./sw-v3.js').catch(()=>{});
  });
})();
