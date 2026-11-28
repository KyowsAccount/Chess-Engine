// Review annotations on the chess.js 0x88 board. Stockfish supplies the move scores.
const values = {p:100,n:320,b:330,r:500,q:900,k:20000};
function kingSafety(file,rank,phase) {
  const middle=14*(rank===0&&[1,2,6].includes(file))-7*rank-12*[3,4].includes(file);
  const end=10*(Math.min(file,7-file)+Math.min(rank,7-rank))-25;
  return Math.floor((middle*phase+end*(24-phase))/24);
}
const offsets = {
  n:[-33,-31,-18,-14,14,18,31,33], b:[-17,-15,15,17],
  r:[-16,-1,1,16], q:[-17,-16,-15,-1,1,15,16,17], k:[-17,-16,-15,-1,1,15,16,17]
};
const pawnSteps={w:[-17,-15],b:[15,17]};
const central=new Uint8Array(128);
for(const sq of [51,52,67,68]) central[sq]=1;
function components(pos) {
  let material=0, center=0, attack=0, defense=0, phase=0;
  const board=pos._board, cover=new Uint8Array(128);
  const files={w:Array(8).fill(0),b:Array(8).fill(0)}, bishops={w:0,b:0};
  for(const p of board) if(p) phase+=({n:1,b:1,r:2,q:4}[p.type]||0);
  for(let sq=0;sq<120;sq++) {
    const p=board[sq];
    if(!p) continue;
    const white=p.color==='w',sign=white?1:-1, bit=white?1:2;
    const enemyKing=pos._kings[white?'b':'w'];
    const file=sq%16, rank=white?7-(sq>>4):sq>>4;
    if(p.type==='k') defense+=sign*kingSafety(file,rank,Math.min(phase,24));
    else material+=sign*values[p.type];
    if(p.type==='p') files[p.color][file]++;
    if(p.type==='b') bishops[p.color]++;
    const sliding=p.type==='b'||p.type==='r'||p.type==='q';
    for(const step of offsets[p.type]||pawnSteps[p.color]) {
      for(let to=sq+step;!(to&0x88);to+=step) {
        cover[to]|=bit;
        if(to!==enemyKing && Math.abs((to>>4)-(enemyKing>>4))<=1 && Math.abs(to%16-enemyKing%16)<=1) attack+=sign*4;
        const target=board[to];
        if(target && target.color!==p.color && target.type!=='k') {
          const margin=values[target.type]-values[p.type];
          attack+=sign*(5+Math.min(28,Math.floor(Math.max(0,margin)/16)));
        }
        if(target||!sliding) break;
      }
    }
  }
  for(let sq=0;sq<120;sq++) {
    const p=board[sq];
    if(p && !(cover[sq] & (p.color==='w'?2:1))) {
      center+=(p.color==='w'?1:-1)*(central[sq]?14:7);
    }
    if(cover[sq]===3 && p && p.type!=='k') defense+=(p.color==='w'?1:-1)*Math.min(32,Math.floor(values[p.type]/12));
  }
  for(const color of ['w','b']) {
    const counts=files[color],sign=color==='w'?1:-1;
    if(bishops[color]>=2) attack+=sign*30;
    counts.forEach((count,i)=>{
      if(!count) return;
      defense-=sign*14*(count-1);
      if(!counts[i-1]&&!counts[i+1]) defense-=sign*10*count;
    });
  }
  return [material,center,attack,defense];
}
function label(loss,isBest,before,runnerUp,forced,sacrifice,mateDistance) {
  if(isBest) {
    if(sacrifice && !forced && before>=0.48 && runnerUp<0.90) return 'Brilhante';
    if(!forced && mateDistance===null && before-runnerUp>=0.18 &&
       ((runnerUp<=0.25 && before>0.25) || (runnerUp<=0.55 && before>=0.80))) return 'Ótimo';
    return 'Melhor';
  }
  for(const [limit,grade] of [[0.02,'Excelente'],[0.05,'Bom'],[0.10,'Imprecisão'],[0.20,'Erro']]) {
    if(loss<=limit+1e-9) return grade;
  }
  return 'Capivarada';
}
function openingKey(fen) {return fen.split(' ').slice(0,4).join(' ')}
async function reviewMove(pos,uci,position,url) {
  const legal=pos.moves({verbose:true});
  const played=legal.find(m=>m.lan===uci);
  if(!played) throw Error('Lance ilegal.');
  await initialize(url);
  const lines=await analyseUci(position);
  const best=lines[0];
  const bestUci=best.pv[0];
  const bestMove=legal.find(m=>m.lan===bestUci);
  if(!bestMove) throw Error('O Stockfish indicou um lance inválido.');
  const actual=lines.find(line=>line.pv[0]===uci)||(await analyseUci(position,uci))[0];
  for(const line of new Set([...lines,actual])) {
    pos.move(line.pv[0]);
    if(pos.isStalemate() || pos.isInsufficientMaterial() || (!pos.isCheckmate() && (pos._halfMoves>=150 || pos._getPositionCount(pos._hash)>=5))) {
      line.expectation=0.5;line.score=0;line.mateDistance=null;
    }
    pos.undo();
  }
  const perspective=pos.turn()==='w'?1:-1;
  const before=best.expectation, after=actual.expectation, loss=Math.max(0,before-after);
  pos.move(uci);
  const key=openingKey(pos.fen());
  const vector=components(pos).map(v=>v*perspective/100);
  const replies=pos.moves({verbose:true});
  const sacrifice=['n','b','r','q'].includes(played.piece) && replies.some(m=>
    m.to===played.to && m.captured && values[played.piece]-(values[played.captured]||0)-values[m.piece]>=150);
  const reply=replies.find(m=>m.lan===actual.pv[1])?.san;
  const forced=legal.length===1;
  const grade=label(loss,uci===bestUci,before,lines[1]?.expectation??before,forced,sacrifice,actual.mateDistance);
  return {vector,playedUci:uci,played:played.san,bestUci,best:bestMove.san,reply,score:actual.score,label:grade,
    loss,forced,book:Object.hasOwn(openingBook,key),opening:openingBook[key]||null,
    priorWhiteExpectation:perspective===1?before:1-before,whiteExpectation:perspective===1?after:1-after,
    checkmate:pos.isCheckmate(),whiteMate:actual.mateDistance===null?null:
      perspective*(actual.mateDistance>0?Math.max(1,actual.mateDistance-1):actual.mateDistance)};

}
async function handle({id,path,data,stockfishUrl}){
  try {
    let result;
    if(path==='/game') {
      const game=new Chess();
      game.loadPgn(data.pgn);
      const history=game.history({verbose:true});
      if(!history.length) throw Error('Cole um PGN com pelo menos um lance.');
      const headers=game.getHeaders(), white=headers.White||'?', black=headers.Black||'?';
      let opening=openingBook[openingKey(history[0].before)]||null;
      result={start:history[0].before,end:game.fen(),white,black,players:white+' × '+black,
        turns:history.map(m=>{
          opening=openingBook[openingKey(m.after)]||opening;
          return {fen:m.before,uci:m.lan,san:m.san,opening};
        })};

    } else {
      const pos=new Chess(data.fen);
      const history=data.history||[];
      for(const previous of history) pos.move(previous);
      let uci=data.uci;
      if(path==='/photo-move') {
        const move=pos.moves({verbose:true}).find(m=>m.after.split(' ')[0]===data.after);
        if(!move) throw Error('Confira as peças, o lado a jogar e os direitos especiais. As imagens precisam diferir por um lance legal.');
        uci=move.lan;
      }
      const position='fen '+new Chess(data.fen).fen()+(history.length?' moves '+history.join(' '):'');
      result=await reviewMove(pos,uci,position,stockfishUrl);
    }
    postMessage({id,result});
  } catch(error) {postMessage({id,error:error.message})}
};

let queue=Promise.resolve();
onmessage=({data})=>{queue=queue.then(()=>handle(data))};
