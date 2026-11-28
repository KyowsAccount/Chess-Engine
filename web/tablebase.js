// Optional Syzygy queries from the analysis worker.
const syzygyEndpoint = 'https://tablebase.lichess.ovh/standard';
const syzygyCategories = ['loss', 'blessed-loss', 'draw', 'cursed-win', 'win'];
const syzygyCache = new Map();
const syzygyCacheLimit = 256;
const syzygyRetryDelay = 10000;
let syzygyRetryAfter = 0;

function syzygyRemember(fen, raw) {
  syzygyCache.delete(fen);
  syzygyCache.set(fen, raw);
  if (syzygyCache.size > syzygyCacheLimit) {
    syzygyCache.delete(syzygyCache.keys().next().value);
  }
}

async function syzygyFetch(fen, timeoutMs) {
  if (syzygyCache.has(fen)) return syzygyCache.get(fen);
  if (Date.now() < syzygyRetryAfter) return null;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(syzygyEndpoint + '?fen=' + encodeURIComponent(fen), {
      credentials: 'omit',
      referrerPolicy: 'no-referrer',
      signal: controller.signal,
    });
    if (response.ok) return await response.json();
    if ([403, 429].includes(response.status) || response.status >= 500) {
      syzygyRetryAfter = Date.now() + syzygyRetryDelay;
    }
  } catch {
    syzygyRetryAfter = Date.now() + syzygyRetryDelay;
  } finally {
    clearTimeout(timer);
  }
  return null;
}

function syzygyResult(raw, perspective) {
  const index = syzygyCategories.indexOf(raw?.category);
  if (index < 0) return null;
  const wdl = perspective * (index - 2) || 0;
  const metric = value => Number.isSafeInteger(value) ? (perspective * value || 0) : null;
  return {
    category: syzygyCategories[wdl + 2],
    wdl,
    expectation: wdl === 2 ? 1 : wdl === -2 ? 0 : 0.5,
    dtz: metric(raw.dtz),
    preciseDtz: metric(raw.precise_dtz),
    dtm: metric(raw.dtm),
  };
}

function syzygyNormalize(raw, legal, playedUci) {
  const result = syzygyResult(raw, 1);
  if (!result || !Array.isArray(raw.moves)) return null;
  const moves = new Map();
  for (const entry of raw.moves) {
    // The server reports each child from the opponent's perspective.
    const child = syzygyResult(entry, -1);
    if (!child || !legal.has(entry.uci) || moves.has(entry.uci)) return null;
    const san = legal.get(entry.uci);
    moves.set(entry.uci, {
      ...child, uci: entry.uci, san, checkmate: san.endsWith('#'), zeroing: entry.zeroing === true,
    });
  }
  if (moves.size !== legal.size) return null;
  const ordered = [...moves.values()].sort((first, second) => second.wdl - first.wdl);
  const best = ordered[0];
  if (best.wdl !== result.wdl) return null;
  return {
    ...result, source: 'syzygy', moves: ordered, best,
    bestMoves: ordered.filter(move => move.wdl === best.wdl), played: moves.get(playedUci),
  };
}

async function probeTablebase(position, uci, {enabled = true, timeoutMs = 800} = {}) {
  if (!enabled) return null;
  const [placement, turn, castling, enPassant, clock] = position.fen().split(' ');
  const halfmoves = Number(clock);
  if ((placement.match(/[prnbqk]/gi) || []).length > 7 || castling !== '-' || halfmoves >= 99) {
    return null;
  }
  if (halfmoves) {
    const keys = [`${placement} ${turn} ${castling} ${enPassant}`];
    for (const move of position.history({verbose: true}).slice(-halfmoves)) {
      keys.push(move.before.split(' ').slice(0, 4).join(' '));
    }
    if (keys.length !== new Set(keys).size) return null;
  }

  const legal = new Map(position.moves({verbose: true}).map(move => [move.lan, move.san]));
  if (!legal.has(uci)) return null;
  // Fullmove number has no effect on the tablebase. Retain the halfmove clock.
  const fen = [placement, turn, castling, enPassant, clock, '1'].join(' ');
  const raw = await syzygyFetch(fen, timeoutMs);
  const result = syzygyNormalize(raw, legal, uci);
  if (result) syzygyRemember(fen, raw);
  return result;
}
