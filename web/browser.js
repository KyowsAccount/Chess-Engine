const workerUrl=URL.createObjectURL(new Blob([document.querySelector('#analysis-code').textContent],{type:'text/javascript'}));
function embeddedUrl(id,type) {
  const bytes=Uint8Array.from(atob(document.getElementById(id).textContent),c=>c.charCodeAt(0));
  return URL.createObjectURL(new Blob([bytes],{type}));
}
const stockfishUrl=embeddedUrl('sf-loader','text/javascript')+'#'+encodeURIComponent(embeddedUrl('sf-wasm','application/wasm'));
let sequence=0;
const engines=[];
const reviewConcurrency=navigator.hardwareConcurrency>=4 && (navigator.deviceMemory ?? 4)>=4?2:1;
const pending=new Map();
const reviewedMoves=new Map();
function cancelReview() {
  for(const engine of engines.splice(0)) engine?.terminate();
  for(const task of pending.values()) task.reject(Error('Análise interrompida.'));
  pending.clear();
}
function getEngine(lane) {
  if(engines[lane]) return engines[lane];
  const engine=engines[lane]=new Worker(workerUrl);
  engine.onmessage=({data:{id,result,error}})=>{
    const task=pending.get(id);
    if(!task) return;
    pending.delete(id);
    if(error) task.reject(Error(error)); else task.resolve(result);
  };
  engine.onerror=cancelReview;
  return engine;
}
const archiveHelp = document.createElement('details');
archiveHelp.hidden = true;
archiveHelp.innerHTML = `<summary>Buscar no arquivo do Chess.com</summary>
  <label for="archivePlayer">Usuário de um dos jogadores</label>
  <input id="archivePlayer" type="text" maxlength="25" autocomplete="off">
  <label for="archiveMonth">Mês em que a partida terminou (opcional)</label>
  <input id="archiveMonth" type="month">
  <p><small>Sem o mês, a busca verifica os arquivos mais recentes. <a href="https://github.com/KyowsAccount/Chess-Engine#ler-o-painel-compartilhar-do-chesscom">Instalar a extensão opcional para importar pelo painel Compartilhar</a>.</small></p>`;
el('url').after(archiveHelp);
const pgnFile = document.createElement('input');
pgnFile.type = 'file';
pgnFile.accept = '.pgn,text/plain,application/x-chess-pgn';
pgnFile.setAttribute('aria-label', 'Abrir arquivo PGN');
el('pgnBox').append(pgnFile);
pgnFile.onchange = async () => {
  const file = pgnFile.files[0];
  if (!file) return;
  try {
    if (file.size > 2_000_000) throw Error('Escolha um arquivo PGN de até 2 MB.');
    el('pgn').value = await file.text();
    await run(false, true);
  } catch (error) { msg(error.message); }
  finally { pgnFile.value = ''; }
};
const pgnButton = document.createElement('button');
pgnButton.className = 'secondary';
pgnButton.textContent = 'Analisar PGN';
pgnButton.onclick = () => run(false, true);
el('pgnBox').append(pgnButton);
el('url').addEventListener('input', () => {
  archiveHelp.hidden = true;
  el('archivePlayer').value = '';
  el('archiveMonth').value = '';
});

let readerRequest=0;
function readInGameTab(target) {
  if(document.documentElement.dataset.pgnReader!=='1') return Promise.resolve(null);
  const id=++readerRequest;
  return new Promise(resolve=>{
    function finish(value) {
      clearTimeout(timer);
      document.removeEventListener('chess-engine-result',onResult);
      resolve(value);
    }
    function onResult(event) {
      if(event.detail?.id===id) finish(event.detail.pgn||null);
    }
    const timer=setTimeout(()=>finish(null),35000);
    document.addEventListener('chess-engine-result',onResult);
    document.dispatchEvent(new CustomEvent('chess-engine-read',{detail:{id,kind:target.kind,game:target.id}}));
  });
}
function chessComGame(path) {
  const match = /^\/(?:[a-z]{2}(?:-[a-z]{2})?\/)?(?:(?:game|analysis\/game)\/(live|daily)|(live|daily)\/game)\/(\d{1,20})\/?$/i.exec(path);
  return match ? { kind: (match[1] || match[2]).toLowerCase(), id: match[3] } : null;
}

async function publicResponse(url, accept = '*/*') {
  const response = await fetch(url, {
    credentials: 'omit', redirect: 'error', headers: { Accept: accept },
    signal: AbortSignal.timeout(10000)
  });
  if (!response.ok) throw Object.assign(Error(String(response.status)), { status: response.status });
  return response;
}

async function chessComArchive(target, player, year, month) {
  const address = 'https://api.chess.com/pub/player/' + player.toLowerCase() + '/games/' + year + '/' + month;
  const { games } = await (await publicResponse(address, 'application/json')).json();
  const entry = Array.isArray(games) && games.find(game => {
    if (typeof game?.pgn !== 'string' || !game.pgn.trim()) return false;
    const link = game.url || /^\[Link "([^"]+)"\]/m.exec(game.pgn)?.[1];
    try {
      const u = new URL(link);
      const match = /^(www\.)?chess\.com$/.test(u.hostname) && u.protocol === 'https:'
        && !u.username && !u.password && !u.port && chessComGame(u.pathname);
      return match && match.kind === target.kind && match.id === target.id;
    } catch { return false; }
  });
  return entry?.pgn || null;
}

function chessComMetadata(data) {
  const names = [], months = [], stack = [data];
  let count = 0;
  while (stack.length && count++ < 10000) {
    const obj = stack.pop();
    if (!obj || typeof obj !== 'object') continue;
    for (const [key, value] of Object.entries(obj)) {
      if (/^(username|user_name|white|black)$/i.test(key) && typeof value === 'string' && /^[a-z0-9_-]{1,25}$/i.test(value) && !names.includes(value)) names.push(value);
      if (/time|date/i.test(key)) {
        let date;
        if (typeof value === 'number' && Number.isFinite(value)) date = new Date(value < 1e11 ? value * 1000 : value);
        else if (typeof value === 'string' && /^\d{4}[.-]\d{2}/.test(value)) date = new Date(value.replace(/^(\d{4})\.(\d{2})\.(\d{2})/, '$1-$2-$3'));
        if (date && date.getUTCFullYear() >= 2005 && date.getUTCFullYear() <= new Date().getUTCFullYear() + 1) {
          const month = date.toISOString().slice(0, 7);
          if (!months.includes(month)) months.push(month);
        }
      }
      if (value && typeof value === 'object') stack.push(value);
    }
  }
  return { names: names.slice(0, 2), months: months.slice(0, 3) };
}

function checkArchiveError(error) {
  if (error.status === 429) throw Error('A API do Chess.com limitou as consultas. Tente mais tarde ou abra o PGN da partida.');
  if (error.status === 403 || error instanceof TypeError) {
    throw Error('Não consegui acessar o arquivo público do Chess.com. Você pode abrir o PGN da partida.');
  }
}

async function chessComSearch(target, names, months, tried = new Set()) {
  const deadline = Date.now() + 30000;
  for (const player of names.slice(0, 2)) {
    if (!/^[a-z0-9_-]{1,25}$/i.test(player)) continue;
    let candidates = months;
    if (!candidates.length) {
      try {
        const data = await (await publicResponse('https://api.chess.com/pub/player/' + player.toLowerCase() + '/games/archives', 'application/json')).json();
        candidates = (Array.isArray(data.archives) ? data.archives : []).map(a => {
          const m = typeof a === 'string' && /^https:\/\/api\.chess\.com\/pub\/player\/[a-z0-9_-]{1,25}\/games\/(\d{4})\/(0[1-9]|1[0-2])$/i.exec(a);
          return m ? m[1] + '-' + m[2] : null;
        }).filter(Boolean).reverse().slice(0, 24);
      } catch (error) { checkArchiveError(error); continue; }
    }
    for (const month of candidates) {
      if (Date.now() >= deadline) return null;
      const key = player.toLowerCase() + '/' + month;
      if (tried.has(key)) continue;
      tried.add(key);
      try {
        const pgn = await chessComArchive(target, player, month.slice(0, 4), month.slice(5, 7));
        if (pgn) return pgn;
      } catch (error) { checkArchiveError(error); }
    }
  }
  return null;
}

async function publicPgn(link) {
  let url;
  try { url = new URL(link.includes('://') ? link : 'https://' + link); }
  catch { throw Error('Cole um link válido de uma partida.'); }
  if (url.protocol !== 'https:' || url.username || url.password || url.port) {
    throw Error('Use o link HTTPS de uma partida pública.');
  }
  const lichess = /^\/(?:(?:embed\/)?game\/)?([a-z0-9]{8})(?:[a-z0-9]{4})?(?:\/(?:black|white))?\/?$/i.exec(url.pathname);
  if (/^(www\.)?lichess\.org$/.test(url.hostname) && lichess) {
    try {
      const endpoint = 'https://lichess.org/game/export/' + lichess[1] + '?clocks=false&evals=false&literate=false';
      const pgn = await (await publicResponse(endpoint, 'application/x-chess-pgn')).text();
      if (!pgn.trim()) throw Error('empty');
      return pgn;
    } catch (error) {
      if (error.status === 404) throw Error('O Lichess não encontrou essa partida. Confira o link.');
      if (error.status === 429) throw Error('O Lichess limitou as consultas. Tente mais tarde ou abra o PGN da partida.');
      throw Error('O Lichess não respondeu à importação. Você pode abrir o arquivo PGN da partida.');
    }
  }
  const target = chessComGame(url.pathname);
  if (!/^(www\.)?chess\.com$/.test(url.hostname) || !target) {
    throw Error('Cole o link de uma partida pública do Lichess ou Chess.com.');
  }
  const manualPlayer = el('archivePlayer').value.trim();
  const manualMonth = /^(\d{4})-(0[1-9]|1[0-2])$/.exec(el('archiveMonth').value);
  if (!archiveHelp.hidden && (manualPlayer || manualMonth)) {
    if (!/^[a-z0-9_-]{1,25}$/i.test(manualPlayer)) throw Error('Informe um usuário válido do Chess.com.');
    const pgn = await chessComSearch(target, [manualPlayer], manualMonth ? [manualMonth[0]] : []);
    if (pgn) return pgn;
    throw Error('A partida não apareceu no arquivo consultado. Confira o usuário, informe o mês ou abra o PGN.');
  }
  const names = [], months = [];
  for (const key of ['username', 'user', 'player']) {
    const value = url.searchParams.get(key);
    if (value && /^[a-z0-9_-]{1,25}$/i.test(value) && !names.includes(value)) names.push(value);
  }
  for (const key of ['date', 'month']) {
    const match = /^(\d{4})[-.](0[1-9]|1[0-2])(?:[-.]\d{2})?$/.exec(url.searchParams.get(key) || '');
    if (match && !months.includes(match[1] + '-' + match[2])) months.push(match[1] + '-' + match[2]);
  }
  const shared = await readInGameTab(target);
  if (shared) return shared;
  const tried = new Set();
  let archiveError;
  const searchArchives = async () => {
    try { return await chessComSearch(target, names, months, tried); }
    catch (error) { archiveError = error; return null; }
  };
  if (names.length && months.length) {
    const pgn = await searchArchives();
    if (pgn) return pgn;
  }
  if (!archiveError) {
    // The unofficial callback can be blocked by the browser's CORS policy.
    try {
      const endpoint = 'https://www.chess.com/callback/' + target.kind + '/game/' + target.id;
      const meta = await (await publicResponse(endpoint, 'application/json')).json();
      const game = meta.game || meta;
      if (typeof game.pgn === 'string' && game.pgn.trim()) return game.pgn;
      const found = chessComMetadata(meta);
      for (const name of found.names) if (!names.includes(name)) names.push(name);
      for (const month of found.months) if (!months.includes(month)) months.push(month);
    } catch (error) {
      if (error.status === 429) archiveError = Error('O Chess.com limitou as consultas. Tente mais tarde ou abra o PGN.');
    }
  }
  const pgn = !archiveError && await searchArchives();
  if (pgn) return pgn;
  archiveHelp.hidden = false;
  archiveHelp.open = true;
  throw archiveError || Error('Não consegui obter a partida automaticamente. Informe um jogador para buscar no arquivo ou abra o PGN.');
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
    if((y<13||y>=35)&&(x<11||x>=37)) continue;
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
      if(cost<distance){best=symbol[0];distance=cost}
    }
    cells.push(best);
  }
  return {placement:compress(data.flipped?cells.reverse():cells)};
}
async function api(path,data,lane=0) {
  if(path==='/diagram') return diagram(data);
  if(path==='/game'&&data.url) data={pgn:await publicPgn(data.url)};
  // The complete history distinguishes repetitions and fifty-move claims.
  const key=path==='/review'?JSON.stringify([data.fen,data.history,data.uci]):null;
  if(key && reviewedMoves.has(key)) return reviewedMoves.get(key);
  const result=await new Promise((resolve,reject)=>{
    const id=++sequence;
    pending.set(id,{resolve,reject});
    getEngine(lane).postMessage({id,path,data,stockfishUrl});
  });
  if(key){
    if(reviewedMoves.size>=512) reviewedMoves.delete(reviewedMoves.keys().next().value);
    reviewedMoves.set(key,result);
  }
  return result;
}
