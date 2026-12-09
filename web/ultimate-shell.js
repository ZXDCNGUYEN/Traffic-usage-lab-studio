'use strict';
(()=>{
  const dictionary=window.TrafficEnglish||{};
  const storageKey='traffic-language';
  let lang='vi';try{if(localStorage.getItem(storageKey)==='en')lang='en'}catch{}
  const textBindings=new Map(),attributeBindings=[];
  const dynamicSelector='.header,.footer,#home-server,#home-ai,#home-role,#public-metrics,#review-status,#v3-role,#twin-result,#twin-map,#weather-result,#replay-result,#heat-note,#heat-map,#traffic-result,#feedback-status,#install-status,#center-status,#route-provider,#route-status,#route-results,#route-map-note';
  const lookup=t=>Object.prototype.hasOwnProperty.call(dictionary,t)?dictionary[t]:null;
  const translate=t=>lang==='en'?(lookup(t)||t):t;
  window.TrafficTranslate=translate;
  function collectText(node){
    const parent=node.parentElement;
    if(!parent||parent.closest('script,style,textarea,[contenteditable],#reviews,.v3-banner,.leaflet-container'))return;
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
  function attrs(){for(const el of document.querySelectorAll('[aria-label],[placeholder],[alt],[title]'))for(const attr of ['aria-label','placeholder','alt','title']){const vi=el.getAttribute(attr),en=lookup(vi);if(en)attributeBindings.push({el,attr,vi,en})}}
  let select,originalTitle;
  function apply(){
    document.documentElement.lang=lang;
    for(const [node,b]of textBindings){if(!node.isConnected){textBindings.delete(node);continue}const next=b[lang];if(node.data!==next)node.data=next;b.rendered=next}
    for(const b of attributeBindings)if(b.el.isConnected&&b.el.getAttribute(b.attr)!==b[lang])b.el.setAttribute(b.attr,b[lang]);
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
      const label=document.createElement('label');label.className='v31-language';label.setAttribute('aria-label','Ngôn ngữ / Language');
      select=document.createElement('select');select.id='language-select';select.setAttribute('aria-label','Ngôn ngữ / Language');
      select.add(new Option('Tiếng Việt (VI)','vi'));select.add(new Option('English (EN)','en'));label.append(select);tools.append(label);
      const theme=document.getElementById('theme-toggle');if(theme)tools.append(theme);header.append(tools);
      select.addEventListener('change',()=>{lang=select.value==='en'?'en':'vi';try{localStorage.setItem(storageKey,lang)}catch{}apply()});
    }
    originalTitle=document.title;scan(document);attrs();apply();
    const observer=new MutationObserver(records=>{let changed=false;for(const m of records){const el=m.target.nodeType===Node.TEXT_NODE?m.target.parentElement:m.target;if(!el?.closest(dynamicSelector))continue;if(m.type==='characterData'){collectText(m.target);changed=true}else for(const n of m.addedNodes){scan(n);changed=true}}if(changed)apply()});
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
