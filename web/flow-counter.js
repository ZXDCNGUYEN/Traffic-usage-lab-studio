'use strict';
// Short-lived anonymous centroids, never sent or saved. Estimates only.
class FlowCounter {
 constructor(){this.reset();}
 reset(){this.tracks=[];this.total=0;this.started=null;this.last=null;}
 update(objects,width,height,now){if(this.started===null||this.last!==null&&now-this.last>5000){this.reset();this.started=now;}this.last=now;const used=new Set(),next=[];for(const d of objects){const [x,y,w,h]=d.bbox,px=(x+w/2)/width,py=(y+h/2)/height;let best=-1,dist=.13;for(let i=0;i<this.tracks.length;i++){const t=this.tracks[i];if(used.has(i)||t.kind!==d.class||now-t.time>2000)continue;const delta=Math.hypot(t.x-px,t.y-py);if(delta<dist){dist=delta;best=i;}}const prev=best>=0?this.tracks[best]:null;if(best>=0)used.add(best);const side=px<.45?-1:px>.55?1:0;let counted=prev?.counted||false,lastSide=prev?.side||0;if(side&&lastSide&&side!==lastSide&&!counted){this.total++;counted=true;}if(side)lastSide=side;next.push({x:px,y:py,kind:d.class,side:lastSide,counted,time:now});}for(let i=0;i<this.tracks.length;i++)if(!used.has(i)&&now-this.tracks[i].time<1200)next.push(this.tracks[i]);this.tracks=next;const seconds=(now-this.started)/1000;return {total:this.total,seconds,rate:seconds>=60?Math.round(this.total*60/seconds*100)/100:null};}
}
if(typeof module!=='undefined')module.exports={FlowCounter};
