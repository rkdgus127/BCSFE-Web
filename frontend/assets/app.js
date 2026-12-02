const $ = (selector) => document.querySelector(selector);
const keyInput = $("#accessKey");
const output = $("#terminalOutput");
const input = $("#terminalInput");
const connectButton = $("#connect");
const stopButton = $("#stop");
const statusPill = $("#statusPill");
const statusText = $("#statusText");
const connectionMessage = $("#connectionMessage");
const uploadButton = $("#chooseFile");
const fileInput = $("#fileInput");
const copyPathButton = $("#copyPath");

let socket = null;
let backendBase = "";
let uploadedPath = "";

function resolveBackend() {
  const configured = (window.APP_CONFIG?.backendUrl || "").trim().replace(/\/$/, "");
  if (configured) return configured;
  if (location.hostname.endsWith("github.io")) return "";
  return location.origin;
}

function setStatus(connected, text) {
  statusPill.classList.toggle("connected", connected);
  statusText.textContent = text;
  input.disabled = !connected;
  $("#sendInput").disabled = !connected;
  stopButton.disabled = !connected;
}

function setMessage(message) {
  connectionMessage.textContent = message;
}

function appendOutput(text) {
  output.textContent += String(text).replace(/\u001b\[[0-?]*[ -/]*[@-~]/g, "");
  output.scrollTop = output.scrollHeight;
}

function getKey() {
  return keyInput.value.trim();
}

async function checkServer() {
  backendBase = resolveBackend();
  if (!backendBase) {
    throw new Error("GitHub Pages를 사용하는 경우 config.js에 백엔드 주소를 설정해 주세요.");
  }
  if (!getKey()) {
    throw new Error("접속 코드를 입력해 주세요.");
  }

  const response = await fetch(`${backendBase}/api/status`, {
    headers: { "X-Access-Key": getKey() }
  });
  if (!response.ok) {
    throw new Error(response.status === 401 ? "접속 코드가 올바르지 않습니다." : "서버에 연결할 수 없습니다.");
  }

  const data = await response.json();
  if (!data.ready) throw new Error("서버에서 BCSFE 패키지를 찾을 수 없습니다.");
  if (data.busy) throw new Error("다른 브라우저에서 이미 실행 중입니다.");
}

async function connect() {
  if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) return;

  connectButton.disabled = true;
  connectButton.textContent = "연결 중";
  setMessage("서버에 연결하고 있습니다.");

  try {
    await checkServer();
    sessionStorage.setItem("bcsfe-web-key", getKey());

    const address = new URL(backendBase);
    address.protocol = address.protocol === "https:" ? "wss:" : "ws:";
    address.pathname = `${address.pathname.replace(/\/$/, "")}/ws`;
    address.search = `key=${encodeURIComponent(getKey())}`;

    socket = new WebSocket(address.toString());

    socket.addEventListener("open", () => {
      setStatus(true, "연결됨");
      connectButton.disabled = true;
      connectButton.textContent = "연결됨";
      setMessage("BCSFE를 실행했습니다.");
      appendOutput("\n[연결됨]\n\n");
      input.focus();
    });

    socket.addEventListener("message", (event) => {
      let message;
      try {
        message = JSON.parse(event.data);
      } catch {
        appendOutput(event.data);
        return;
      }

      if (message.type === "output") appendOutput(message.data);
      if (message.type === "status") setMessage(message.data);
      if (message.type === "error") {
        appendOutput(`\n[오류] ${message.data}\n`);
        setMessage(message.data);
      }
      if (message.type === "exit") {
        appendOutput(`\n[프로세스 종료: ${message.data}]\n`);
        setStatus(false, "실행 종료");
        connectButton.disabled = false;
        connectButton.textContent = "연결";
      }
    });

    socket.addEventListener("close", (event) => {
      setStatus(false, event.code === 4401 ? "인증 실패" : "연결 안 됨");
      connectButton.disabled = false;
      connectButton.textContent = "연결";
      if (event.code === 4401) setMessage("접속 코드가 올바르지 않습니다.");
      else if (event.code === 4409) setMessage("다른 브라우저에서 이미 실행 중입니다.");
      else if (event.code !== 1000) setMessage("연결이 종료되었습니다. 다시 연결해 주세요.");
    });

    socket.addEventListener("error", () => {
      setMessage("연결에 실패했습니다. 서버 주소와 네트워크를 확인해 주세요.");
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
  if (socket && socket.readyState === WebSocket.OPEN) {
    socket.send(JSON.stringify({ type: "stop" }));
    socket.close(1000, "사용자 종료");
  }
  setStatus(false, "종료 중");
  connectButton.disabled = false;
  connectButton.textContent = "연결";
  setMessage("BCSFE를 종료했습니다.");
}

async function uploadSelectedFile(file) {
  if (!file) return;
  backendBase = resolveBackend();

  if (!backendBase || !getKey()) {
    setMessage("파일을 전송하려면 서버 주소와 접속 코드가 필요합니다.");
    return;
  }
  if (file.size > 20 * 1024 * 1024) {
    setMessage("파일 크기는 20MB 이하만 가능합니다.");
    return;
  }

  uploadButton.disabled = true;
  uploadButton.textContent = "전송 중";

  try {
    const form = new FormData();
    form.append("file", file);
    const response = await fetch(`${backendBase}/api/upload`, {
      method: "POST",
      headers: { "X-Access-Key": getKey() },
      body: form
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "파일 전송에 실패했습니다.");

    uploadedPath = data.path;
    copyPathButton.hidden = false;
    appendOutput(`\n파일 전송 완료\n${uploadedPath}\n`);
    setMessage("파일을 서버로 전송했습니다.");
  } catch (error) {
    setMessage(error.message);
  } finally {
    uploadButton.disabled = false;
    uploadButton.textContent = "파일 전송";
    fileInput.value = "";
  }
}

connectButton.addEventListener("click", connect);
stopButton.addEventListener("click", stopSession);
$("#terminalForm").addEventListener("submit", sendInput);
$("#clearTerminal").addEventListener("click", () => {
  output.textContent = "";
});
uploadButton.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", () => uploadSelectedFile(fileInput.files?.[0]));
copyPathButton.addEventListener("click", async () => {
  if (!uploadedPath) return;
  try {
    await navigator.clipboard.writeText(uploadedPath);
    setMessage("파일 경로를 복사했습니다.");
  } catch {
    appendOutput(`\n${uploadedPath}\n`);
    setMessage("콘솔에 표시된 경로를 복사해 주세요.");
  }
});
keyInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter") connect();
});

const savedKey = sessionStorage.getItem("bcsfe-web-key");
if (savedKey) keyInput.value = savedKey;
backendBase = resolveBackend();
if (!backendBase) setMessage("GitHub Pages를 사용하는 경우 config.js에 백엔드 주소를 설정해 주세요.");

window.addEventListener("beforeunload", () => {
  if (socket && socket.readyState === WebSocket.OPEN) socket.close();
});
