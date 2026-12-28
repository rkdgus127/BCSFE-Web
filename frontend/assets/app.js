const $ = (selector) => document.querySelector(selector);

const keyInput = $("#accessKey");
const output = $("#terminalOutput");
const input = $("#terminalInput");
const connectButton = $("#connect");
const sendButton = $("#sendInput");
const stopButton = $("#stop");
const statusPill = $("#statusPill");
const statusText = $("#statusText");
const connectionMessage = $("#connectionMessage");

let socket = null;

function setStatus(connected, text) {
  statusPill.classList.toggle("connected", connected);
  statusText.textContent = text;
  input.disabled = !connected;
  sendButton.disabled = !connected;
  stopButton.disabled = !connected;
}

function setMessage(message) {
  connectionMessage.textContent = message;
}

function appendOutput(text) {
  const cleanText = String(text).replace(/\u001b\[[0-?]*[ -/]*[@-~]/g, "");
  output.textContent += cleanText;
  output.scrollTop = output.scrollHeight;
}

function handleMessage(event) {
  const message = JSON.parse(event.data);

  if (message.type === "output") {
    appendOutput(message.data);
    return;
  }

  if (message.type === "status") {
    setStatus(true, "연결됨");
    connectButton.disabled = true;
    connectButton.textContent = "연결됨";
    setMessage(message.data);
    input.focus();
    return;
  }

  if (message.type === "error") {
    appendOutput(`\n[오류] ${message.data}\n`);
    setMessage(message.data);
    return;
  }

  if (message.type === "exit") {
    appendOutput(`\n[프로세스 종료: ${message.data}]\n`);
    setStatus(false, "실행 종료");
    connectButton.disabled = false;
    connectButton.textContent = "연결";
  }
}

async function connect() {
  if (socket && [WebSocket.OPEN, WebSocket.CONNECTING].includes(socket.readyState)) return;

  const key = keyInput.value.trim();
  if (!key) {
    setMessage("접속 코드를 입력해 주세요.");
    return;
  }

  connectButton.disabled = true;
  connectButton.textContent = "연결 중";
  setMessage("서버에 연결하고 있습니다.");

  try {
    const response = await fetch("/api/status", {
      headers: { "X-Access-Key": key },
    });

    if (response.status === 401) throw new Error("접속 코드가 올바르지 않습니다.");
    if (response.status === 503) throw new Error("서버 접속 코드가 설정되지 않았습니다.");
    if (!response.ok) throw new Error("서버에 연결할 수 없습니다.");

    const server = await response.json();
    if (!server.ready) throw new Error("서버에서 BCSFE를 찾을 수 없습니다.");
    if (server.busy) throw new Error("이미 다른 사용자가 실행 중입니다.");

    const address = new URL("/ws", location.origin);
    address.protocol = location.protocol === "https:" ? "wss:" : "ws:";
    socket = new WebSocket(address);

    socket.addEventListener("open", () => {
      socket.send(JSON.stringify({ type: "auth", key }));
    });
    socket.addEventListener("message", handleMessage);
    socket.addEventListener("close", (event) => {
      setStatus(false, event.code === 4401 ? "인증 실패" : "연결 안 됨");
      connectButton.disabled = false;
      connectButton.textContent = "연결";

      if (event.code === 4401) setMessage("접속 코드가 올바르지 않습니다.");
      else if (event.code === 4409) setMessage("이미 다른 사용자가 실행 중입니다.");
      else if (event.code !== 1000) setMessage("연결이 종료되었습니다. 다시 연결해 주세요.");
    });
    socket.addEventListener("error", () => {
      setMessage("연결에 실패했습니다. 잠시 후 다시 시도해 주세요.");
    });
  } catch (error) {
    setStatus(false, "연결 실패");
    connectButton.disabled = false;
    connectButton.textContent = "연결";
    setMessage(error.message);
  }
}

function sendInput(event) {
  event.preventDefault();
  const value = input.value;

  if (!value.trim() || !socket || socket.readyState !== WebSocket.OPEN) return;

  socket.send(JSON.stringify({ type: "input", data: value }));
  appendOutput(`\n> ${value}\n`);
  input.value = "";
  input.focus();
}

function stopSession() {
  if (!socket || socket.readyState !== WebSocket.OPEN) return;

  socket.send(JSON.stringify({ type: "stop" }));
  setStatus(false, "종료 중");
  setMessage("BCSFE를 종료하고 있습니다.");
}

connectButton.addEventListener("click", connect);
stopButton.addEventListener("click", stopSession);
$("#terminalForm").addEventListener("submit", sendInput);
$("#clearTerminal").addEventListener("click", () => {
  output.textContent = "";
});
keyInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter") connect();
});

window.addEventListener("beforeunload", () => {
  if (socket && socket.readyState === WebSocket.OPEN) socket.close();
});
