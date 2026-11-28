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
    function armTimeout() {
      clearTimeout(waiting?.timer);
      return setTimeout(()=>discardEngine(Error('O Stockfish parou de responder. Tente novamente.')),180000);
    }
    waiting={accept,resolve,reject,armTimeout,timer:armTimeout()};
    for(const cmd of commands) sfWorker.postMessage(cmd);
  });
}
function initialize(url) {
  if(ready) return ready;
  sfWorker=new Worker(url);
  sfWorker.onerror=()=>discardEngine(Error('Não foi possível iniciar o Stockfish 19 Lite.'));
  sfWorker.onmessage=({data})=>{
    if(typeof data!=='string' || !waiting) return;
    waiting.timer=waiting.armTimeout();
    const result=waiting.accept(data);
    if(result!==undefined) {
      clearTimeout(waiting.timer);
      waiting.resolve(result);
      waiting=null;
    }
  };
  ready=command(['uci'],line=>line==='uciok'?true:undefined)
    .then(()=>command(['setoption name UCI_ShowWDL value true','isready'],line=>line==='readyok'?true:undefined));
  return ready;
}
async function analyseUci(position, onlyMove) {
  const lines=new Map();
  await command([
    'setoption name MultiPV value '+(onlyMove?1:2),
    'position '+position,
    'go depth 24'+(onlyMove?' searchmoves '+onlyMove:'')
  ],line=>{
    if(line.startsWith('bestmove ')) return true;
    const score=/\bscore (cp|mate) (-?\d+)\b/.exec(line);
    const pv=/\bpv (.+)$/.exec(line);
    const wdl=/\bwdl (\d+) (\d+) (\d+)\b/.exec(line);
    if(!wdl || !score || !pv || /\b(lowerbound|upperbound)\b/.test(line)) return;
    const index=Number(/\bmultipv (\d+)/.exec(line)?.[1]||1);
    const n=Number(score[2]), isMate=score[1]==='mate';
    lines.set(index,{expectation:(Number(wdl[1])+Number(wdl[2])/2)/1000,mateDistance:isMate?n:null,
      score:isMate?(n>0?'Mate em ':'Sofre mate em ')+Math.abs(n):n/100,pv:pv[1].trim().split(/\s+/)});
  });
  if(!lines.has(1)) throw Error('O Stockfish não devolveu uma linha válida para a posição.');
  return [lines.get(1),lines.get(2)].filter(Boolean);
}
