'use strict';
window.TrafficReport = (()=>{
 const safe=v=>{const s=String(v??'');return typeof v==='number'?s:/^[\s]*[=+\-@]/.test(s)?"'"+s:s};
 const xml=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'}[c]));
 function save(content,name,type){const u=URL.createObjectURL(new Blob([content],{type}));const a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
 function csv(rows,name){save('\ufeff'+rows.map(r=>r.map(v=>'"'+safe(v).replace(/"/g,'""')+'"').join(',')).join('\r\n'),name+'.csv','text/csv;charset=utf-8')}
 function excel(rows,name){save(TrafficXLSX.workbook(rows),name+'.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')}
 function chart(svg,series){const ns='http://www.w3.org/2000/svg';svg.replaceChildren();const all=series.flat().filter(Number.isFinite);if(!all.length)return;const max=Math.max(1,...all),len=Math.max(...series.map(s=>s.length)); const el=(tag,attrs,text)=>{const n=document.createElementNS(ns,tag);for(const [k,v]of Object.entries(attrs))n.setAttribute(k,v);if(text)n.textContent=text;return n};for(let i=0;i<=4;i++){const y=15+i*35;svg.append(el('line',{x1:45,y1:y,x2:590,y2:y,stroke:'#9aa9b7','stroke-opacity':.35}),el('text',{x:4,y:y+4},(max*(1-i/4)).toFixed(1)))}series.forEach((s,i)=>{const points=s.map((v,j)=>`${45+545*j/Math.max(1,len-1)},${155-140*v/max}`).join(' ');const color=['#2787d9','#e8a526'][i%2];svg.append(el('polyline',{points,style:'stroke:'+color}));if(s.length===1)svg.append(el('circle',{cx:45,cy:155-140*s[0]/max,r:4,fill:color}));});}
 return {csv,excel,chart};})();
