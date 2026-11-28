// This adapter runs in the chess-rules worker. Its caller serializes reviews.
let sfWorker, waiting, ready;
function discardEngine(error) {
  clearTimeout(waiting?.timer);
  const reject=waiting?.reject;
  waiting=null;
  sfWorker?.terminate();
  sfWorker=null;
  ready=null;
  reject?.(error);
}
function command(commands, accept) {
  return new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>discardEngine(Error('O Stockfish demorou para responder. Tente novamente.')),60000);
    waiting={accept,resolve,reject,timer};
    for(const cmd of commands) sfWorker.postMessage(cmd);
  });
}
function initialize(url) {
  if(ready) return ready;
  sfWorker=new Worker(url);
  sfWorker.onerror=()=>discardEngine(Error('Não foi possível iniciar o Stockfish 19 Lite.'));
  sfWorker.onmessage=({data})=>{
    if(typeof data!=='string' || !waiting) return;
    const result=waiting.accept(data);
    if(result!==undefined) {
      clearTimeout(waiting.timer);
      waiting.resolve(result);
      waiting=null;
    }
  };
  ready=command(['uci'],line=>line==='uciok'?true:undefined)
    .then(()=>command(['isready'],line=>line==='readyok'?true:undefined));
  return ready;
}
async function analyseUci(position, onlyMove) {
  const lines=new Map();
  await command([
    'setoption name MultiPV value '+(onlyMove?1:2),
    'position '+position,
    'go depth 12'+(onlyMove?' searchmoves '+onlyMove:'')
  ],line=>{
    if(line.startsWith('bestmove ')) return true;
    const score=/\bscore (cp|mate) (-?\d+)\b/.exec(line);
    const pv=/\bpv (.+)$/.exec(line);
    if(!score || !pv || /\b(lowerbound|upperbound)\b/.test(line)) return;
    const index=Number(/\bmultipv (\d+)/.exec(line)?.[1]||1);
    const n=Number(score[2]), isMate=score[1]==='mate';
    lines.set(index,{value:isMate?Math.sign(n)*(mate-Math.abs(n)):n,
      score:isMate?(n>0?'Mate em ':'Sofre mate em ')+Math.abs(n):n/100,pv:pv[1].trim().split(/\s+/)});
  });
  if(!lines.has(1)) throw Error('O Stockfish não devolveu uma linha válida para a posição.');
  return [lines.get(1),lines.get(2)].filter(Boolean);
}
