const workerUrl=URL.createObjectURL(new Blob([document.querySelector('#analysis-code').textContent],{type:'text/javascript'}));
const engine=new Worker(workerUrl), pending=new Map();
let sequence=0;
engine.onmessage=({data:{id,result,error}})=>{
  const task=pending.get(id);
  pending.delete(id);
  if(error) task.reject(Error(error)); else task.resolve(result);
};
async function publicPgn(link) {
  const url=new URL(link);
  if(url.protocol!=='https:') throw Error('Use um link HTTPS de uma partida pública.');
  const lichess=/^\/([a-z0-9]{8})(?:[a-z0-9]{4})?(?:\/(?:black|white))?\/?$/i.exec(url.pathname);
  const chesscom=/^\/game\/(live|daily)\/(\d+)\/?$/.exec(url.pathname);
  const get=async url=>{
    const r=await fetch(url,{credentials:'omit',signal:AbortSignal.timeout(15000)});
    if(!r.ok) throw Error('Partida indisponível');
    return r;
  };
  try {
    if(/^(www\.)?lichess\.org$/.test(url.hostname)&&lichess) return await (await get('https://lichess.org/game/export/'+lichess[1])).text();
    if(/^(www\.)?chess\.com$/.test(url.hostname)&&chesscom) {
      const [,kind,id]=chesscom;
      const meta=await (await get('https://www.chess.com/callback/'+kind+'/game/'+id)).json();
      const g=meta.game||meta;
      if(typeof g.pgn==='string') return g.pgn;
      const h=g.pgnHeaders||{}, month=/^(\d{4})[.-](\d{2})/.exec(h.EndDate||h.Date||'');
      if(month && h.White) {
        const archive=await (await get('https://api.chess.com/pub/player/'+encodeURIComponent(h.White)+'/games/'+month[1]+'/'+month[2])).json();
        const entry=archive.games.find(g=>new URL(g.url).pathname==='/game/'+kind+'/'+id);
        if(entry) return entry.pgn;
      }
      throw Error('PGN indisponível');
    }
  } catch {throw Error('O site de origem não disponibilizou a partida. Apague o link e cole o PGN exportado.')}
  throw Error('Cole o link de uma partida pública do Lichess ou Chess.com.');
}
function tileDescriptor(pixels) {
  const corners=[[],[],[]];
  for(const y0 of [2,42]) for(const x0 of [2,42]) for(let y=y0;y<y0+4;y++) for(let x=x0;x<x0+4;x++) {
    for(let k=0;k<3;k++) corners[k].push(pixels[4*(y*48+x)+k]);
  }
  const bg=corners.map(c=>c.sort((a,b)=>a-b)[32]);
  const mask=new Uint8Array(48*48);
  let left=48,top=48,right=0,bottom=0,count=0;
  for(let y=3;y<45;y++) for(let x=3;x<45;x++) {
    if((y<9||y>=39)&&(x<8||x>=40)) continue;
    const i=y*48+x;
    if(bg.some((v,k)=>Math.abs(pixels[i*4+k]-v)>37)) {
      mask[i]=1;count++;left=Math.min(left,x);right=Math.max(right,x);top=Math.min(top,y);bottom=Math.max(bottom,y);
    }
  }
  if(count<45) return null;
  const descriptor=[];
  for(let y=0;y<28;y++) for(let x=0;x<24;x++) {
    const i=48*(top+Math.floor((y+0.5)*(bottom-top+1)/28))+left+Math.floor((x+0.5)*(right-left+1)/24);
    descriptor.push(mask[i]*255,mask[i]?(pixels[i*4]+pixels[i*4+1]+pixels[i*4+2])/3:128);
  }
  return descriptor;
}
const pieceSamples=Object.entries(JSON.parse(document.querySelector('#piece-samples').textContent))
  .map(([piece,sample])=>[piece,Uint8Array.from(atob(sample),c=>c.charCodeAt(0))]);
async function diagram(data) {
  const img=new Image();
  img.src='data:image/png;base64,'+data.image;
  await img.decode();
  if(Math.min(img.width,img.height)<96||Math.abs(img.width/img.height-1)>0.06) throw Error('Recorte apenas o quadrado do tabuleiro.');
  const c=document.createElement('canvas');
  c.width=c.height=384;
  const ctx=c.getContext('2d',{willReadFrequently:true});
  ctx.drawImage(img,0,0,384,384);
  const cells=[];
  for(let i=0;i<64;i++) {
    const tile=tileDescriptor(ctx.getImageData(48*(i%8),48*(i>>3),48,48).data);
    let best='.',distance=Infinity;
    if(tile) for(const [symbol,reference] of pieceSamples) {
      const cost=tile.reduce((sum,v,j)=>sum+Math.abs(reference[j]-v),0);
      if(cost<distance){best=symbol;distance=cost}
    }
    cells.push(best);
  }
  return {placement:compress(data.flipped?cells.reverse():cells)};
}
async function api(path,data) {
  if(path==='/diagram') return diagram(data);
  if(path==='/game'&&data.url) data={pgn:await publicPgn(data.url)};
  return new Promise((resolve,reject)=>{
    const id=++sequence;
    pending.set(id,{resolve,reject});
    engine.postMessage({id,path,data});
  });
}
