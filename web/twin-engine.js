'use strict';
// Deterministic fluid queues, 1 second step. All inputs are synthetic; no road control.
(function(root){
 function run(config={}) {
 const bounded=(v,min,max,def)=>Number.isFinite(Number(v))?Math.max(min,Math.min(max,Number(v))):def;
 const demand=bounded(config.demand,0,2400,950), cross=bounded(config.cross,0,2400,700), cycle=bounded(config.cycle,30,150,80), green=bounded(config.green,10,90,50)/100, duration=600;
 const weather=({dry:1,rain:.78,heavy:.58})[config.weather]||1;const cap=1800/3600*weather*(config.closed?.5:1), q=[0,0],frames=[];let served=0,arrived=0,wait=0,peak=0;
 for(let t=0;t<duration;t++) {const a=[demand/3600,cross/3600];arrived+=a[0]+a[1];q[0]+=a[0];q[1]+=a[1];const phase=t%cycle,active=phase<cycle*green-2?0:phase>=cycle*green&&phase<cycle-2?1:-1;if(active>=0){let d=Math.min(q[active],cap);q[active]-=d;served+=d;}wait+=q[0]+q[1];peak=Math.max(peak,q[0]+q[1]);if(t%5===0||t===duration-1)frames.push({t:t+1,north:q[0],east:q[1],phase:active,served,arrived});}
 return {frames,arrived,served,remaining:q[0]+q[1],peak,delay:arrived?wait/arrived:0,duration};
 }
 if(typeof module!=='undefined')module.exports={run};else root.TrafficTwin={run};
})(typeof window==='undefined'?globalThis:window);
