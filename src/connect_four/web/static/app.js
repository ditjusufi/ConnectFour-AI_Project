"use strict";

const ROWS = 6;
const COLS = 7;
const HUMAN = 1;
const COMPUTER = 2;
const DROP_MS = 560;
const MIN_THINK_MS = 650;
const TOAST_MS = 2800;
const RESULT_DELAY_MS = 1100;
const LEVELS = { easy: ["Easy", 1], medium: ["Medium", 2], hard: ["Hard", 3] };
const RESULT_TEXT = {
  human_won: "You win! Fantastic moves!",
  ai_won: "I win this time! Fancy a rematch?",
  draw: "It's a draw! We're evenly matched.",
};
const RESULT_CARD = {
  human_won: ["You win!", "Fantastic moves! Ready for another round?"],
  ai_won: ["I win this time!", "Good game! Fancy a rematch?"],
  draw: ["It's a draw!", "We're evenly matched."],
};
const FRIENDLY_ERRORS = [
  [/is full/, "That column is full, try another one!"],
  [/already over/, "This game is over. Press New game to play again!"],
  [/still thinking/, "Hang on, I'm still thinking!"],
  [/Unknown game/, "I lost track of this game. Let's start a new one!"],
];
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

const state = {
  gameId: null,
  board: [],
  difficulty: "easy",
  starter: "you",
  status: "playing",
  lastMove: null,
  busy: false,
  scores: JSON.parse(sessionStorage.getItem("scores") || '{"you":0,"computer":0,"draws":0}'),
};

const $ = (id) => document.getElementById(id);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
let toastTimer = null;
let resultTimer = null;

async function post(url, body) {
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await response.json();
    return response.ok ? { data } : { error: data.error };
  } catch {
    return { error: "I can't reach the game. Is the server still running?" };
  }
}

function buildBoard() {
  const cells = $("cells");
  const columns = $("columns");
  const ghosts = $("ghost-row");
  cells.replaceChildren();
  columns.replaceChildren();
  ghosts.replaceChildren();
  for (let row = 0; row < ROWS; row++) {
    for (let col = 0; col < COLS; col++) {
      const cell = document.createElement("div");
      cell.className = "cell";
      cell.id = `cell-${row}-${col}`;
      cells.append(cell);
    }
  }
  for (let col = 0; col < COLS; col++) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "column";
    button.dataset.col = col;
    button.setAttribute("aria-label", `Drop a disc in column ${col + 1}`);
    button.addEventListener("click", () => play(col));
    button.addEventListener("mouseenter", () => showGhost(col));
    button.addEventListener("focus", () => showGhost(col));
    button.addEventListener("mouseleave", () => showGhost(null));
    button.addEventListener("blur", () => showGhost(null));
    columns.append(button);
    const slot = document.createElement("div");
    slot.className = "ghost-slot";
    ghosts.append(slot);
  }
}

function makeDisc(player) {
  const disc = document.createElement("div");
  disc.className = `disc p${player}`;
  return disc;
}

function placeDisc(row, col, player, animate) {
  const cell = $(`cell-${row}-${col}`);
  const disc = makeDisc(player);
  if (animate && !reducedMotion.matches) {
    const board = $("board").getBoundingClientRect();
    const box = cell.getBoundingClientRect();
    disc.style.setProperty("--fall", `${box.bottom - board.top + 12}px`);
    disc.classList.add("drop");
  }
  cell.replaceChildren(disc);
}

function drawBoard(board) {
  for (let row = 0; row < ROWS; row++) {
    for (let col = 0; col < COLS; col++) {
      const cell = $(`cell-${row}-${col}`);
      const player = board[row][col];
      if (player === 0) {
        cell.replaceChildren();
      } else if (!cell.firstChild || !cell.firstChild.classList.contains(`p${player}`)) {
        placeDisc(row, col, player, false);
      }
    }
  }
}

function markLastMove(row, col) {
  document.querySelectorAll(".disc.last").forEach((disc) => disc.classList.remove("last"));
  state.lastMove = [row, col];
  const disc = $(`cell-${row}-${col}`).firstChild;
  if (disc) disc.classList.add("last");
}

function lowestEmptyRow(col) {
  for (let row = ROWS - 1; row >= 0; row--) {
    if (state.board[row][col] === 0) return row;
  }
  return null;
}

function showGhost(col) {
  const slots = $("ghost-row").children;
  for (let i = 0; i < slots.length; i++) {
    const show = i === col && canPlay() && state.board[0][i] === 0;
    slots[i].replaceChildren(...(show ? [makeDisc(HUMAN)] : []));
  }
}

function canPlay() {
  return state.gameId !== null && !state.busy && state.status === "playing";
}

function setStatus(kind, text) {
  const status = $("status");
  status.className = `status ${kind}`;
  status.textContent = text;
  if (kind === "thinking") {
    const dots = document.createElement("span");
    dots.className = "dots";
    dots.setAttribute("aria-hidden", "true");
    dots.append(document.createElement("span"), document.createElement("span"), document.createElement("span"));
    status.append(dots);
  }
  $("board").classList.toggle("locked", kind !== "playing");
}

function showToast(message) {
  const friendly = FRIENDLY_ERRORS.find(([pattern]) => pattern.test(message));
  const toast = $("toast");
  toast.textContent = friendly ? friendly[1] : message;
  toast.hidden = false;
  placeToast(toast);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toast.hidden = true; }, TOAST_MS);
}

function placeToast(toast) {
  if ($("game-screen").hidden) {
    toast.style.top = "";
    return;
  }
  const ghostRow = $("ghost-row").getBoundingClientRect();
  const top = ghostRow.top + (ghostRow.height - toast.offsetHeight) / 2;
  toast.style.top = `${Math.max(8, top)}px`;
}

function showResult(status) {
  const [title, text] = RESULT_CARD[status];
  $("result-title").textContent = title;
  $("result-text").textContent = text;
  $("result").className = `result ${status}`;
  $("result").hidden = false;
  $("play-again").focus({ preventScroll: true });
}

function hideResult() {
  clearTimeout(resultTimer);
  $("result").hidden = true;
}

function showLevel(difficulty) {
  const [name, pips] = LEVELS[difficulty];
  $("level-name").textContent = name;
  $("level-badge").className = `badge ${difficulty}`;
  $("level-badge").querySelector(".pips").replaceChildren(...Array.from({ length: pips }, () => document.createElement("i")));
}

function showScores() {
  $("score-you").textContent = state.scores.you;
  $("score-computer").textContent = state.scores.computer;
  $("score-draws").textContent = state.scores.draws;
}

function confetti() {
  if (reducedMotion.matches) return;
  const box = $("confetti");
  const colours = ["#ff8f7e", "#ffe08a", "#cdbdf4", "#c4eedc", "#d6eaff", "#ffc9b8"];
  for (let i = 0; i < 90; i++) {
    const piece = document.createElement("span");
    piece.style.left = `${Math.random() * 100}%`;
    piece.style.background = colours[i % colours.length];
    piece.style.animationDuration = `${2.2 + Math.random() * 1.8}s`;
    piece.style.animationDelay = `${Math.random() * 0.6}s`;
    piece.style.setProperty("--drift", `${Math.random() * 160 - 80}px`);
    piece.style.setProperty("--spin", `${Math.random() * 720 - 360}deg`);
    box.append(piece);
  }
  setTimeout(() => box.replaceChildren(), 4800);
}

function applyResult(data) {
  state.board = data.board;
  state.status = data.status;
  drawBoard(data.board);
  if (data.ai_column) {
    markLastMove(data.ai_row, data.ai_column - 1);
  } else if (data.human_column) {
    markLastMove(data.human_row, data.human_column - 1);
  }
  if (data.status === "playing") {
    setStatus("playing", "Your turn!");
    return;
  }
  for (const [row, col] of data.winning_cells) {
    $(`cell-${row}-${col}`).firstChild.classList.add("win");
  }
  setStatus(data.status, RESULT_TEXT[data.status]);
  const key = { human_won: "you", ai_won: "computer", draw: "draws" }[data.status];
  state.scores[key] += 1;
  sessionStorage.setItem("scores", JSON.stringify(state.scores));
  showScores();
  if (data.status === "human_won") confetti();
  resultTimer = setTimeout(() => showResult(data.status), RESULT_DELAY_MS);
  if (data.save_warning) showToast(data.save_warning);
}

async function dropComputerDisc(data) {
  if (data.ai_column === null || data.ai_column === undefined) return;
  placeDisc(data.ai_row, data.ai_column - 1, COMPUTER, true);
  markLastMove(data.ai_row, data.ai_column - 1);
  await sleep(reducedMotion.matches ? 0 : DROP_MS);
}

async function startGame(difficulty) {
  hideResult();
  state.difficulty = difficulty;
  state.busy = true;
  const result = await post("/api/new-game", { difficulty, starter: state.starter });
  if (result.error) {
    state.busy = false;
    showToast(result.error);
    return;
  }
  const data = result.data;
  state.gameId = data.game_id;
  state.board = Array.from({ length: ROWS }, () => Array(COLS).fill(0));
  state.status = "playing";
  state.lastMove = null;
  showLevel(difficulty);
  $("start-screen").hidden = true;
  $("game-screen").hidden = false;
  buildBoard();
  showScores();
  if (data.ai_column) {
    setStatus("thinking", "Hmm, let me think");
    await sleep(MIN_THINK_MS);
    await dropComputerDisc(data);
  }
  state.busy = false;
  applyResult(data);
}

async function play(col) {
  if (state.gameId === null || state.busy || $("game-screen").hidden || $("help").open) return;
  state.busy = true;
  showGhost(null);
  const previous = state.lastMove;
  const row = state.status === "playing" ? lowestEmptyRow(col) : null;
  if (row !== null) {
    state.board[row][col] = HUMAN;
    placeDisc(row, col, HUMAN, true);
    markLastMove(row, col);
    setStatus("thinking", "Hmm, let me think");
  }
  const [result] = await Promise.all([
    post("/api/move", { game_id: state.gameId, column: col + 1 }),
    sleep(row !== null ? MIN_THINK_MS : 0),
  ]);
  if (result.error) {
    if (row !== null) {
      state.board[row][col] = 0;
      $(`cell-${row}-${col}`).replaceChildren();
      if (previous) markLastMove(...previous);
      setStatus("playing", "Your turn!");
    }
    state.busy = false;
    showToast(result.error);
    return;
  }
  await dropComputerDisc(result.data);
  state.busy = false;
  applyResult(result.data);
}

document.querySelectorAll(".toggle-option").forEach((option) => {
  option.addEventListener("click", () => {
    state.starter = option.dataset.starter;
    document.querySelectorAll(".toggle-option").forEach((other) => {
      other.setAttribute("aria-checked", String(other === option));
    });
  });
});

document.querySelectorAll(".level").forEach((button) => {
  button.addEventListener("click", () => startGame(button.dataset.difficulty));
});

$("new-game").addEventListener("click", () => {
  if (!state.busy) startGame(state.difficulty);
});

$("play-again").addEventListener("click", () => {
  if (!state.busy) startGame(state.difficulty);
});

$("see-board").addEventListener("click", hideResult);

$("change-level").addEventListener("click", () => {
  if (state.busy) return;
  hideResult();
  state.gameId = null;
  $("game-screen").hidden = true;
  $("start-screen").hidden = false;
});

$("help-button").addEventListener("click", () => $("help").showModal());

$("help").addEventListener("click", (event) => {
  if (event.target === $("help")) $("help").close();
});

document.addEventListener("keydown", (event) => {
  if ($("help").open) return;
  if (event.key === "Escape") hideResult();
  const number = Number(event.key);
  if (Number.isInteger(number) && number >= 1 && number <= COLS && !event.ctrlKey && !event.altKey && !event.metaKey) {
    play(number - 1);
  }
});
