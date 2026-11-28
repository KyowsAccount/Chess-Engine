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
function evaluate(pos) {
  let phase=0, score=0;
  const files={w:Array(8).fill(0),b:Array(8).fill(0)}, bishops={w:0,b:0};
  for(const p of pos._board) if(p) phase+=({n:1,b:1,r:2,q:4}[p.type]||0);
  for(let sq=0;sq<120;sq++) {
    const p=pos._board[sq];
    if(!p) continue;
    if(p.type==='p') files[p.color][sq%16]++;
    if(p.type==='b') bishops[p.color]++;
    const row=sq>>4, white=p.color==='w';
    score+=(white?1:-1)*(values[p.type]+bonuses(p.type,sq%16,white?7-row:row,Math.min(phase,24)));
  }
  for(const color of ['w','b']) {
    const counts=files[color];
    let value=bishops[color]>=2?30:0;
    counts.forEach((count,i)=>{
      if(!count) return;
      value-=14*(count-1);
      if(!counts[i-1]&&!counts[i+1]) value-=10*count;
    });
    score+=(color==='w'?1:-1)*value;
  }
  return pos.turn()==='w'?score:-score;
}
function search(pos,depth,ply,alpha,beta) {
  const checked=pos.isCheck();
  let moves=pos._moves();
  if(!moves.length) return checked?-mate+ply:0;
  if(pos.isInsufficientMaterial()||pos._halfMoves>=150) return 0;
  let best=-mate-1;
  if(depth<=0 && (!checked || depth===-2)) {
    best=evaluate(pos);
    if(depth===-2 || best>=beta) return best;
    alpha=Math.max(alpha,best);
    moves=moves.filter(m=>m.captured||m.promotion);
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
function reviewMove(pos,uci) {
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
    const score=-search(pos,2,1,-mate-1,Math.min(mate+1,-best+150));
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
  return {label:label(best,playedScore,legal.length===1,book,playedScore-alternative>=150,sacrifice),played:pos._moveToSan(played,legal),best:pos._moveToSan(bestMove,legal),score};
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
