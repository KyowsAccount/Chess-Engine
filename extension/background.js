// Executed on the requested game in its own tab. Only read visible sharing controls.
async function readSharedPgn(path) {
  if(location.origin!=='https://www.chess.com' || location.pathname.replace(/\/$/,'')!==path) {
    throw Error('A página aberta não corresponde à partida.');
  }
  const shown=e=>e.getClientRects().length>0;
  const normalize=text=>(text||'').trim().toLowerCase();
  function control(pattern) {
    return [...document.querySelectorAll('button,[role="button"],[role="tab"],a[aria-label]')]
      .find(e=>shown(e) && ['aria-label','title','data-cy','data-tooltip-target'].map(k=>e.getAttribute(k))
        .concat(e.textContent).some(text=>pattern.test(normalize(text))));
  }
  let opened=false, selected=false;
  for(let i=0;i<42;i++) {
    const fields=document.querySelectorAll('textarea,pre,code,[contenteditable="true"]');
    for(const field of fields) {
      if(!shown(field)) continue;
      const text=(field.value||field.textContent||'').trim();
      if(text.length<=2000000 && /^\[\w+\s+"/.test(text) && /(?:^|\s)\d+\.(?:\s|[a-zA-Z])/.test(text)) return text;
    }
    const tab=control(/^(?:pgn|notação pgn|game pgn|partida pgn)$/);
    if(tab && !selected) {tab.click();selected=true;}
    else if(!opened && !selected) {
      const share=control(/^(?:share|compartilhar)(?:$|[ -](?:game|partida|jogo|button|menu))/);
      if(share) {share.click();opened=true;}
    }
    await new Promise(resolve=>setTimeout(resolve,350));
  }
  throw Error('O painel Compartilhar não disponibilizou o texto do PGN.');
}
let busy=false;
chrome.runtime.onMessage.addListener((request,sender,reply)=>{
  if(!sender.tab || !sender.url?.startsWith('https://kyowsaccount.github.io/Chess-Engine/') ||
    !['live','daily'].includes(request.kind) || !/^\d{1,20}$/.test(request.game)) return;
  if(busy) {reply({error:'Uma importação do Chess.com já está em andamento.'});return;}
  busy=true;
  (async()=>{
    const path='/game/'+request.kind+'/'+request.game;
    const tab=await chrome.tabs.create({url:'https://www.chess.com'+path,active:false});
    try {
      for(let i=0;i<36;i++) {
        const state=await chrome.tabs.get(tab.id);
        if(state.status==='complete' && state.url?.startsWith('https://www.chess.com/')) {
          const [response]=await chrome.scripting.executeScript({target:{tabId:tab.id},func:readSharedPgn,args:[path]});
          if(!response?.result) throw Error('O Chess.com não disponibilizou o painel de PGN.');
          return {pgn:response.result};
        }
        await new Promise(resolve=>setTimeout(resolve,300));
      }
      throw Error('A partida demorou para abrir no Chess.com.');
    } finally {
      // Only close the temporary import tab if it still displays this game.
      const state=await chrome.tabs.get(tab.id).catch(()=>null);
      if(state?.url && new URL(state.url).pathname.replace(/\/$/,'')===path) {
        await chrome.tabs.remove(tab.id).catch(()=>{});
      }
    }
  })().then(reply,error=>reply({error:error.message})).finally(()=>{busy=false});
  return true;
});
