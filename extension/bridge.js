// This content script exists only on the public analyzer's project path.
document.documentElement.dataset.pgnReader='1';
document.addEventListener('chess-engine-read',async event=>{
  const {id,kind,game}=event.detail||{};
  if(!Number.isSafeInteger(id)||!['live','daily'].includes(kind)||!/^\d{1,20}$/.test(game)) return;
  let answer;
  try { answer=await chrome.runtime.sendMessage({kind,game}); }
  catch { answer={error:'Recarregue o analisador após ativar a extensão.'}; }
  document.dispatchEvent(new CustomEvent('chess-engine-result',{detail:{id,...answer}}));
});
