/* ============================================================
   Scrabble – frontend game logic
   ============================================================ */

"use strict";

// ── Tile score reference ──────────────────────────────────────
const TILE_SCORES = {
  A:1, B:3, C:3, D:2, E:1, F:4, G:2, H:4, I:1, J:8, K:5,
  L:1, M:3, N:1, O:1, P:3, Q:10, R:1, S:1, T:1, U:1, V:4,
  W:4, X:8, Y:4, Z:10, ' ':0,
};

const PREMIUM_LABELS = { TW:'TW', DW:'DW', TL:'TL', DL:'DL', ST:'★' };
const PREMIUM_CLASSES = { TW:'tw', DW:'dw', TL:'tl', DL:'dl', ST:'st' };

// ── State ─────────────────────────────────────────────────────
let state = null;          // last game state from server
let pending = [];          // [{r,c,letter,rackIdx}] not yet submitted
let selectedRackIdx = null;
let exchangeMode = false;
let exchangeLetters = [];  // rack indices marked for exchange

// blank tile resolution
let blankResolveCallback = null;

// ── DOM refs ──────────────────────────────────────────────────
const $board        = document.getElementById('board');
const $rack         = document.getElementById('rack');
const $msgBox       = document.getElementById('message-box');
const $playerScore  = document.getElementById('player-score');
const $aiScore      = document.getElementById('ai-score');
const $tilesLeft    = document.getElementById('tiles-remaining');
const $btnPlay      = document.getElementById('btn-play');
const $btnPass      = document.getElementById('btn-pass');
const $btnExchange  = document.getElementById('btn-exchange');
const $btnConfirmEx = document.getElementById('btn-confirm-exchange');
const $btnCancelEx  = document.getElementById('btn-cancel-exchange');
const $btnRecall    = document.getElementById('btn-recall');
const $btnNew       = document.getElementById('btn-new');
const $exchangeBanner = document.getElementById('exchange-banner');
const $blankModal   = document.getElementById('blank-modal');
const $blankLetters = document.getElementById('blank-letters');
const $gameoverOverlay = document.getElementById('gameover-overlay');
const $gameoverTitle   = document.getElementById('gameover-title');
const $gameoverBody    = document.getElementById('gameover-body');
const $btnNewAfter  = document.getElementById('btn-new-after');

// ── Utility ───────────────────────────────────────────────────
function msg(text, cls='msg-info') {
  const p = document.createElement('p');
  p.className = cls;
  p.textContent = text;
  $msgBox.appendChild(p);
  $msgBox.scrollTop = $msgBox.scrollHeight;
}

function clearPending() {
  pending = [];
  selectedRackIdx = null;
}

function setButtonsEnabled(enabled) {
  [$btnPlay, $btnPass, $btnExchange, $btnRecall].forEach(b => b.disabled = !enabled);
}

// ── API calls ─────────────────────────────────────────────────
async function api(path, method='GET', body=null) {
  const opts = { method, headers: {'Content-Type':'application/json'} };
  if (body) opts.body = JSON.stringify(body);
  const res = await fetch(path, opts);
  return res.json();
}

// ── Board rendering ───────────────────────────────────────────
function buildBoard(boardData) {
  $board.innerHTML = '';
  const grid    = boardData.grid;
  const premium = boardData.premium;  // "r,c" -> type

  for (let r = 0; r < 15; r++) {
    for (let c = 0; c < 15; c++) {
      const cell = document.createElement('div');
      cell.className = 'cell';
      cell.dataset.r = r;
      cell.dataset.c = c;

      const key = `${r},${c}`;
      const prem = premium[key];

      if (grid[r][c]) {
        // Permanent tile
        cell.classList.add('has-tile');
        cell.appendChild(makeTileEl(grid[r][c], false));
      } else {
        // Check if a pending tile is placed here
        const pend = pending.find(p => p.r === r && p.c === c);
        if (pend) {
          const tileEl = makeTileEl(pend.letter, true);
          tileEl.dataset.pendIdx = pending.indexOf(pend);
          tileEl.addEventListener('click', () => recallTile(r, c));
          cell.appendChild(tileEl);
        } else if (prem) {
          cell.classList.add(PREMIUM_CLASSES[prem]);
          cell.textContent = PREMIUM_LABELS[prem];
        }
        cell.addEventListener('click', () => handleCellClick(r, c));
        cell.addEventListener('dragover',  e => { e.preventDefault(); cell.classList.add('drop-target'); });
        cell.addEventListener('dragleave', () => cell.classList.remove('drop-target'));
        cell.addEventListener('drop',      e => handleDrop(e, r, c));
      }

      $board.appendChild(cell);
    }
  }
}

function makeTileEl(letter, isPlaced) {
  const div = document.createElement('div');
  div.className = 'tile' + (isPlaced ? ' placed' : '');
  const score = TILE_SCORES[letter === ' ' ? ' ' : letter] ?? 0;
  div.innerHTML = `${letter === ' ' ? '&nbsp;' : letter}<span class="score">${score || ''}</span>`;
  if (letter === ' ') div.classList.add('blank');
  return div;
}

// ── Rack rendering ────────────────────────────────────────────
function buildRack(rackLetters) {
  $rack.innerHTML = '';
  rackLetters.forEach((letter, idx) => {
    // Skip letters that are already placed in pending
    if (pending.find(p => p.rackIdx === idx)) return;

    const div = document.createElement('div');
    div.className = 'tile rack-tile';
    if (exchangeMode && exchangeLetters.includes(idx)) div.classList.add('exchange-marked');
    if (selectedRackIdx === idx) div.classList.add('selected');
    const score = TILE_SCORES[letter] ?? 0;
    div.innerHTML = `${letter === ' ' ? '&nbsp;' : letter}<span class="score">${score || ''}</span>`;
    if (letter === ' ') div.classList.add('blank');

    div.draggable = true;
    div.dataset.rackIdx = idx;

    div.addEventListener('click', () => handleRackClick(idx));
    div.addEventListener('dragstart', e => {
      e.dataTransfer.setData('rackIdx', idx);
      selectedRackIdx = idx;
    });

    $rack.appendChild(div);
  });
}

// ── Interaction ───────────────────────────────────────────────
function handleRackClick(idx) {
  if (exchangeMode) {
    if (exchangeLetters.includes(idx)) {
      exchangeLetters = exchangeLetters.filter(i => i !== idx);
    } else {
      exchangeLetters.push(idx);
    }
    buildRack(state.player_rack);
    return;
  }
  selectedRackIdx = (selectedRackIdx === idx) ? null : idx;
  buildRack(state.player_rack);
}

function handleCellClick(r, c) {
  if (!state || state.game_over || state.turn !== 'player') return;
  if (selectedRackIdx === null) return;

  const letter = state.player_rack[selectedRackIdx];
  if (letter === ' ') {
    // blank tile – ask for letter
    askBlankLetter(chosen => placeTile(r, c, chosen, selectedRackIdx));
  } else {
    placeTile(r, c, letter, selectedRackIdx);
  }
}

function handleDrop(e, r, c) {
  e.preventDefault();
  document.querySelectorAll('.drop-target').forEach(el => el.classList.remove('drop-target'));
  const idx = parseInt(e.dataTransfer.getData('rackIdx'));
  if (isNaN(idx)) return;
  const letter = state.player_rack[idx];
  if (letter === ' ') {
    askBlankLetter(chosen => placeTile(r, c, chosen, idx));
  } else {
    placeTile(r, c, letter, idx);
  }
}

function placeTile(r, c, letter, rackIdx) {
  if (!state) return;
  // Can't place on existing board tile
  if (state.board.grid[r][c]) { msg('Square already occupied.', 'msg-error'); return; }
  // Can't place if pending already covers square
  if (pending.find(p => p.r === r && p.c === c)) { msg('You already placed a tile there.', 'msg-error'); return; }

  pending.push({ r, c, letter: letter.toUpperCase(), rackIdx });
  selectedRackIdx = null;
  renderGame();
}

function recallTile(r, c) {
  pending = pending.filter(p => !(p.r === r && p.c === c));
  renderGame();
}

// ── Blank tile modal ──────────────────────────────────────────
function askBlankLetter(callback) {
  blankResolveCallback = callback;
  $blankModal.classList.add('open');
}

function setupBlankModal() {
  $blankLetters.innerHTML = '';
  'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('').forEach(letter => {
    const btn = document.createElement('button');
    btn.className = 'blank-btn';
    btn.textContent = letter;
    btn.addEventListener('click', () => {
      $blankModal.classList.remove('open');
      if (blankResolveCallback) blankResolveCallback(letter);
      blankResolveCallback = null;
    });
    $blankLetters.appendChild(btn);
  });
}

// ── Full render ───────────────────────────────────────────────
function renderGame() {
  if (!state) return;
  buildBoard(state.board);
  buildRack(state.player_rack);
  $playerScore.textContent = state.player_score;
  $aiScore.textContent     = state.ai_score;
  $tilesLeft.textContent   = `Tiles in bag: ${state.tiles_remaining}`;

  const myTurn = state.turn === 'player' && !state.game_over;
  setButtonsEnabled(myTurn);
  if (state.game_over) showGameOver();
}

// ── Action handlers ───────────────────────────────────────────
async function playMove() {
  if (!pending.length) { msg('Place at least one tile first.', 'msg-error'); return; }
  setButtonsEnabled(false);

  const placements = pending.map(p => ({ r: p.r, c: p.c, letter: p.letter }));
  const data = await api('/api/play', 'POST', { placements });

  if (data.error) {
    msg(data.error, 'msg-error');
    setButtonsEnabled(true);
    return;
  }

  clearPending();
  state = data.state;
  msg(`You played: ${data.words.join(', ')} (+${data.score} pts)`, 'msg-success');

  if (data.ai_move) {
    if (data.ai_move.type === 'pass') {
      msg('AI passed.', 'msg-ai');
    } else {
      msg(`AI played: ${data.ai_move.words.join(', ')} (+${data.ai_move.score} pts)`, 'msg-ai');
    }
  }

  renderGame();
}

async function passTurn() {
  setButtonsEnabled(false);
  const data = await api('/api/pass', 'POST');
  if (data.error) { msg(data.error, 'msg-error'); setButtonsEnabled(true); return; }
  state = data.state;
  msg('You passed.', 'msg-info');
  if (data.ai_move) {
    if (data.ai_move.type === 'pass') msg('AI passed.', 'msg-ai');
    else msg(`AI played: ${data.ai_move.words.join(', ')} (+${data.ai_move.score} pts)`, 'msg-ai');
  }
  renderGame();
}

async function confirmExchange() {
  if (!exchangeLetters.length) { msg('Select tiles to exchange first.', 'msg-error'); return; }
  const letters = exchangeLetters.map(i => state.player_rack[i]);
  setButtonsEnabled(false);

  const data = await api('/api/exchange', 'POST', { letters });
  if (data.error) { msg(data.error, 'msg-error'); setButtonsEnabled(true); return; }

  state = data.state;
  msg(`You exchanged ${letters.length} tile(s).`, 'msg-info');
  if (data.ai_move) {
    if (data.ai_move.type === 'pass') msg('AI passed.', 'msg-ai');
    else msg(`AI played: ${data.ai_move.words.join(', ')} (+${data.ai_move.score} pts)`, 'msg-ai');
  }

  cancelExchange();
  renderGame();
}

function startExchangeMode() {
  // Recall all pending tiles first
  clearPending();
  exchangeMode = true;
  exchangeLetters = [];
  $exchangeBanner.classList.add('active');
  $btnExchange.style.display = 'none';
  $btnConfirmEx.style.display = '';
  $btnCancelEx.style.display  = '';
  $btnPlay.disabled = true;
  $btnPass.disabled = true;
  renderGame();
}

function cancelExchange() {
  exchangeMode = false;
  exchangeLetters = [];
  $exchangeBanner.classList.remove('active');
  $btnExchange.style.display = '';
  $btnConfirmEx.style.display = 'none';
  $btnCancelEx.style.display  = 'none';
}

function recallAll() {
  clearPending();
  renderGame();
}

async function newGame() {
  $gameoverOverlay.classList.remove('open');
  $msgBox.innerHTML = '';
  clearPending();
  cancelExchange();
  const data = await api('/api/new_game', 'POST');
  state = data;
  msg('New game started. Your turn!', 'msg-info');
  renderGame();
}

// ── Game over ─────────────────────────────────────────────────
function showGameOver() {
  let title = '';
  if (state.winner === 'player') title = 'You Win! 🎉';
  else if (state.winner === 'ai') title = 'AI Wins!';
  else title = "It's a Tie!";
  $gameoverTitle.textContent = title;
  $gameoverBody.innerHTML =
    `Your score: <strong>${state.player_score}</strong><br>` +
    `AI score: <strong>${state.ai_score}</strong>`;
  $gameoverOverlay.classList.add('open');
}

// ── Bootstrap ─────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {
  setupBlankModal();

  $btnPlay.addEventListener('click', playMove);
  $btnPass.addEventListener('click', passTurn);
  $btnExchange.addEventListener('click', startExchangeMode);
  $btnConfirmEx.addEventListener('click', confirmExchange);
  $btnCancelEx.addEventListener('click', () => { cancelExchange(); renderGame(); });
  $btnRecall.addEventListener('click', recallAll);
  $btnNew.addEventListener('click', newGame);
  $btnNewAfter.addEventListener('click', newGame);

  // Try to load existing game, otherwise start new
  const existing = await api('/api/state');
  if (existing.error) {
    await newGame();
  } else {
    state = existing;
    msg('Welcome back! Game resumed.', 'msg-info');
    renderGame();
  }
});
