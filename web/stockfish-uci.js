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
    .then(()=>command(['isready'],line=>line==='readyok'?true:undefined));
  return ready;
}
// WinPercent curve used by Lichess, with scores relative to the side to move.
function advantage(cp) {
  return 1/(1+Math.exp(-0.00368208*cp));
}
async function analyseUci(position, depth, moves=[]) {
  const lines=new Map();
  let bestMove;
  await command([
    'setoption name MultiPV value 2',
    'position '+position,
    'go depth '+depth+(moves.length?' searchmoves '+moves.join(' '):'')
  ],line=>{
    if(line.startsWith('bestmove ')){
      bestMove=line.split(/\s+/)[1];
      return true;
    }
    const score=/\bscore (cp|mate) (-?\d+)\b/.exec(line);
    const pv=/\bpv (.+)$/.exec(line);
    const reached=/\bdepth (\d+)\b/.exec(line);
    if(!score||!pv||!reached||/\b(lowerbound|upperbound)\b/.test(line)) return;
    const index=Number(/\bmultipv (\d+)/.exec(line)?.[1]||1);
    const n=Number(score[2]), isMate=score[1]==='mate';
    const lineDepth=Number(reached[1]);
    if(!lines.has(lineDepth)) lines.set(lineDepth,new Map());
    lines.get(lineDepth).set(index,{
      depth:lineDepth, expectation:isMate?Number(n>0):advantage(n),mateDistance:isMate?n:null,
      score:isMate?(n>0?'Mate em ':'Sofre mate em ')+Math.abs(n):n/100,pv:pv[1].trim().split(/\s+/)
    });
  });
  for(const reached of [...lines.keys()].sort((a,b)=>b-a)){
    const batch=lines.get(reached);
    if(batch.get(1)?.pv[0]===bestMove && (batch.has(2)||![...lines.values()].some(row=>row.has(2)))){
      return [...batch.values()].sort((a,b)=>Number(b.pv[0]===bestMove)-Number(a.pv[0]===bestMove));
    }
  }
  throw Error('A busca terminou sem variantes comparáveis. Tente analisar novamente.');
}
