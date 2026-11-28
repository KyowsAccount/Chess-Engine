// Search the legal moves of a chess.js 1.4 position in a background worker.
// Its 0x88 board indexes a8 at zero and successive ranks 16 squares apart.
const values = {p:100,n:320,b:330,r:500,q:900,k:20000};
const mate = 100000;
function bonuses(type, file, rank, phase) {
  const inner = Math.min(file,7-file), center = inner+Math.min(rank,7-rank);
  switch(type) {
    case 'p': return 7*Math.max(rank-1,0)+4*inner+10*([3,4].includes(rank)&&[3,4].includes(file));
    case 'n': return 12*center-45;
    case 'b': return 5*center+5*(rank>0)-20;
    case 'r': return 2*inner+12*(rank===6);
    case 'q': return 2*center-4*Math.max(rank-1,0);
    case 'k': {
      const middle=14*(rank===0&&[1,2,6].includes(file))-7*rank-12*[3,4].includes(file);
      return Math.floor((middle*phase+(10*center-25)*(24-phase))/24);
    }
  }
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
    const positional=bonuses(p.type,file,rank,Math.min(phase,24));
    if(p.type==='k') defense+=sign*positional;
    else {material+=sign*values[p.type];center+=sign*positional}
    center+=sign*14*central[sq];
    if(p.type==='p') files[p.color][file]++;
    if(p.type==='b') bishops[p.color]++;
    const sliding=p.type==='b'||p.type==='r'||p.type==='q';
    for(const step of offsets[p.type]||pawnSteps[p.color]) {
      for(let to=sq+step;!(to&0x88);to+=step) {
        cover[to]|=bit;
        center+=sign*9*central[to];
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
function evaluate(pos) {
  const [material,center,attack,defense]=components(pos);
  return (pos.turn()==='w'?1:-1)*(material+center+attack+defense);
}
// Each review runs synchronously in its worker. Reuse bounds only at the
// same horizon and ply (mate distance) and with the same draw clock.
const searchCache=new Map();
function search(pos,depth,ply,alpha,beta) {
  const key=pos._hash;
  const hit=searchCache.get(key);
  if(hit && hit.depth===depth && hit.ply===ply && hit.clock===pos._halfMoves) {
    if(hit.bound==='exact' || (hit.bound==='lower' && hit.score>=beta) ||
       (hit.bound==='upper' && hit.score<=alpha)) return hit.score;
  }
  const score=searchPosition(pos,depth,ply,alpha,beta);
  if(searchCache.size<60000 || hit) {
    const bound=score>=beta?'lower':score<=alpha?'upper':'exact';
    searchCache.set(key,{score,depth,ply,clock:pos._halfMoves,bound});
  }
  return score;
}
function searchPosition(pos,depth,ply,alpha,beta) {
  const checked=pos.isCheck();
  let moves=pos._moves();
  if(!moves.length) return checked?-mate+ply:0;
  if(pos.isInsufficientMaterial()||pos._halfMoves>=150) return 0;
  let best=-mate-1;
  if(depth<=0 && (!checked || depth===-4)) {
    best=evaluate(pos);
    if(depth===-4 || best>=beta) return best;
    alpha=Math.max(alpha,best);
    moves=moves.filter(m=>{
      if(m.captured||m.promotion) return true;
      if(depth!==0) return false;
      pos._makeMove(m);
      const check=pos.isCheck();
      pos._undoMove();
      return check;
    });
  }
  const priority=m=>10*((values[m.captured]||0)+(values[m.promotion]||0))-(m.captured?values[m.piece]:0);
  moves.sort((a,b)=>priority(b)-priority(a));
  for(const m of moves) {
    pos._makeMove(m);
    best=Math.max(best,-search(pos,depth-1,ply+1,-beta,-alpha));
    pos._undoMove();
    alpha=Math.max(alpha,best);
    if(alpha>=beta) break;
  }
  return best;
}
function label(best,played,forced,book,unique,sacrifice) {
  if(forced) return 'Forçado';
  if(book) return 'Livro';
  if(best===played && sacrifice && played>=-30) return 'Brilhante';
  if(best===played && unique && Math.abs(played)<99000) return 'Ótimo';
  if(best>99000 && Math.abs(played)<99000 && played>=-100) return 'Falta';
  if(best>=180 && best<99000 && played>=-80 && played<=50) return 'Falta';
  if(best===played) return 'Melhor';
  if(best < -99000) return 'Bom';
  if(played < -99000) return 'Capivarada';
  if(best > 99000) return played>99000?'Excelente':played>=200?'Erro':'Capivarada';
  const loss=best-played;
  for(const [limit,name] of [[25,'Excelente'],[60,'Bom'],[120,'Imprecisão'],[250,'Erro']]) {
    if(loss<=limit) return name;
  }
  return 'Capivarada';
}
function reviewMove(pos,uci,depth=3) {
  searchCache.clear();
  const legal=pos._moves(), toUci=m=>algebraic(m.from)+algebraic(m.to)+(m.promotion||'');
  const played=legal.find(m=>toUci(m)===uci);
  if(!played) throw Error('Lance ilegal.');
  let best=-mate-1, playedScore, bestMove;
  let alternative=-mate-1, sacrifice=false;
  for(const move of [played,...legal.filter(m=>m!==played)]) {
    pos._makeMove(move);
    if(move===played && ['n','b','r','q'].includes(move.piece)) {
      sacrifice=pos._moves().some(reply=>reply.to===move.to && reply.captured &&
        values[move.piece]-(values[move.captured]||0)-values[reply.piece]>=150);
    }
    const score=-search(pos,depth-1,1,-mate-1,Math.min(mate+1,-best+150));
    pos._undoMove();
    if(move===played) playedScore=score;
    if(move!==played) alternative=Math.max(alternative,score);
    if(score>best) {best=score;bestMove=move}
  }
  const score=Math.abs(playedScore)>99000
    ? (playedScore>0?'Mate em ':'Sofre mate em ')+Math.ceil((mate-Math.abs(playedScore))/2)
    : playedScore/100;
  const key=pos.fen().split(' ').slice(0,3).join(' ');
  const book=openingBook[key]?.includes(uci);
  const grade=label(best,playedScore,legal.length===1,book,playedScore-alternative>=150,sacrifice);
  if(grade==='Capivarada' && depth===3 && playedScore!==-mate+2) return reviewMove(pos,uci,4);
  const perspective=pos.turn()==='w'?1:-1;
  pos._makeMove(played);
  const vector=components(pos).map(value=>perspective*value/100);
  pos._undoMove();
  return {vector,label:grade,played:pos._moveToSan(played,legal),best:pos._moveToSan(bestMove,legal),score};
}
onmessage=({data:{id,path,data}})=>{
  try {
    let result;
    if(path==='/game') {
      const game=new Chess();
      game.loadPgn(data.pgn);
      const history=game.history({verbose:true});
      if(!history.length) throw Error('Cole um PGN com pelo menos um lance.');
      result={start:history[0].before,end:game.fen(),players:[game.getHeaders().White,game.getHeaders().Black].map(p=>p||'?').join(' × '),
        turns:history.map(m=>({fen:m.before,uci:m.lan,san:m.san}))};
    } else {
      const pos=new Chess(data.fen);
      let uci=data.uci;
      if(path==='/photo-move') {
        const move=pos.moves({verbose:true}).find(m=>m.after.split(' ')[0]===data.after);
        if(!move) throw Error('Confira as peças, o lado a jogar e os direitos especiais. As imagens precisam diferir por um lance legal.');
        uci=move.lan;
      }
      result=reviewMove(pos,uci);
    }
    postMessage({id,result});
  } catch(error) {postMessage({id,error:error.message})}
};
