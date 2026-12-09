'use strict';
(function(root){
 const avg=a=>a.length?a.reduce((s,x)=>s+x,0)/a.length:null;
 function compare(rows){const a=rows.filter(x=>x.series==='reference').map(x=>x.value),b=rows.filter(x=>x.series==='observed').map(x=>x.value);const r=avg(a),o=avg(b);return {reference:r,observed:o,referenceN:a.length,observedN:b.length,delta:r===null||o===null?null:o-r,percent:r===null||r===0||o===null?null:100*(o-r)/r};}
 function predict(rows,now){ // Same location, source, unit, and complete 15-minute bins. No fabricated missing buckets.
 const bin=900,end=Math.floor(now/bin)*bin;const m=new Map();for(const r of rows){if(r.series!=='observed'||r.metric!=='flow_vehicles_per_min'||!Number.isFinite(r.value))continue;const k=Math.floor(r.observed_at/bin)*bin;if(k>=end||k<end-12*bin)continue;if(!m.has(k))m.set(k,[]);m.get(k).push(r.value);}
 const values=[];for(let k=end-12*bin;k<end;k+=bin){const a=m.get(k);if(a?.length>=2)values.push({time:k,v:avg(a)});else values.length=0;}
 if(values.length<8)return {ok:false,reason:'Cần ít nhất 8 khoảng 15 phút liên tiếp, mỗi khoảng ít nhất 2 số đo, tại cùng đoạn đường.'};
 // Persistence baseline, backtest one-step MAE.
 const mae=avg(values.slice(1).map((r,i)=>Math.abs(r.v-values[i].v)));const last=values.at(-1).v;
 return {ok:true,mae,samples:values.length,points:[1,2,3,4].map(i=>({minutes:i*15,value:last})),note:'Dự báo nền giữ nguyên mức cuối; MAE kiểm tra một bước trên dữ liệu quá khứ, không phải khoảng tin cậy.'};
 }
 function pairedErrors(pairs){if(!Array.isArray(pairs)||!pairs.length||pairs.length>1000||pairs.some(p=>!Array.isArray(p)||p.length!==2||p.some(v=>!Number.isFinite(v)||v<0||v>1e9)))return null;const diffs=pairs.map(([r,o])=>o-r),nonzero=pairs.filter(([r])=>r>0);return {n:pairs.length,mae:avg(diffs.map(Math.abs)),rmse:Math.sqrt(avg(diffs.map(d=>d*d))),bias:avg(diffs),mape:nonzero.length?avg(nonzero.map(([r,o])=>100*Math.abs(o-r)/r)):null,mapeN:nonzero.length};}
 function fuel(km,l100,kg){return {liters:km*l100/100,co2:km*l100/100*kg};}
 function optimize(config,run){let best=null;for(let cycle=40;cycle<=120;cycle+=10)for(let green=20;green<=80;green+=5){const r=run({...config,cycle,green});if(!best||r.delay<best.result.delay)best={cycle,green,result:r};}return best;}
 function congestion(rows,threshold,now){const a=rows.filter(r=>r.series==='observed'&&r.metric==='avg_speed_kmh'&&r.observed_at>=now-1800&&r.observed_at<=now);if(a.length<5||Math.max(...a.map(x=>x.observed_at))-Math.min(...a.map(x=>x.observed_at))<300)return {ok:false};const mean=avg(a.map(r=>r.value));return {ok:true,mean,samples:a.length,flag:mean<threshold};}
 const api={avg,compare,predict,pairedErrors,fuel,optimize,congestion};if(typeof module!=='undefined')module.exports=api;else root.TrafficInsights=api;
})(typeof window==='undefined'?globalThis:window);
