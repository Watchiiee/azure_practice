const $ = (s) => document.querySelector(s);
const msgs = $("#messages");
const input = $("#userInput");
const sendBtn = $("#sendBtn");
const resetBtn = $("#resetBtn");

// PDF 업로드 관련 요소
const fileInput = $("#fileInput");
const uploadArea = $("#uploadArea");
const fileList = $("#fileList");
const uploadBtn = $("#uploadBtn");
const fileSelectBtn = $("#fileSelectBtn");

// 이메일 관련 요소
const emailInput = $("#emailInput");
const sendEmailBtn = $("#sendEmailBtn");

// 전역 변수
let selectedFiles = [];
let currentQuery = "";

function nowTime(){
  const d = new Date();
  return d.toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'});
}

function escapeHtml(s){
  return s.replace(/[&<>"']/g, (m)=>({ "&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;" }[m]));
}

// ultra-light markdown (bold, code, codeblock, list, newlines)
function mdToHtml(text){
  if(!text) return "";
  // ``` code block ```
  text = text.replace(/```([\s\S]*?)```/g, (_, code)=>{
    return `<pre><code>${escapeHtml(code.trim())}</code></pre>`;
  });
  // inline code
  text = text.replace(/`([^`]+)`/g, (_, c)=>`<code>${escapeHtml(c)}</code>`);
  // **bold**
  text = text.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  // * list
  text = text.replace(/^\s*[-*]\s+(.*)$/gm, "<li>$1</li>");
  text = text.replace(/(<li>.*<\/li>)/gs, "<ul>$1</ul>");
  // newlines → paragraphs
  text = text.split(/\n{2,}/).map(p=>`<p>${p.replace(/\n/g,"<br>")}</p>`).join("");
  return text;
}

function addBubble(html, who="bot"){
  const wrap = document.createElement("div");
  wrap.className = `bubble ${who}`;
  const md = document.createElement("div");
  md.className = "md";
  md.innerHTML = html;
  wrap.appendChild(md);

  const t = document.createElement("span");
  t.className = "time";
  t.textContent = nowTime();
  wrap.appendChild(t);

  msgs.appendChild(wrap);
  msgs.scrollTop = msgs.scrollHeight;
}

let typingEl = null;
function showTyping(){
  typingEl = document.createElement("div");
  typingEl.className = "bubble bot";
  typingEl.innerHTML = `<div class="md"><p>입력 중…</p></div>`;
  msgs.appendChild(typingEl);
  msgs.scrollTop = msgs.scrollHeight;
}
function hideTyping(){
  if(typingEl){ msgs.removeChild(typingEl); typingEl=null; }
}

async function send(){
  const q = (input.value || "").trim();
  if(!q) return;
  
  // 현재 질문을 저장 (이메일 전송용)
  currentQuery = q;
  
  addBubble(mdToHtml(escapeHtml(q)), "user");
  input.value = "";
  input.focus();

  sendBtn.disabled = true;
  showTyping();
  try{
    const res = await fetch("/api/chat",{
      method:"POST",
      headers:{ "Content-Type":"application/json" },
      body: JSON.stringify({ query: q })
    });
    hideTyping();

    if(!res.ok){
      addBubble(mdToHtml(`❌ 오류: ${res.status}`), "bot");
      return;
    }
    const data = await res.json();
    const ans = data.answer || "";
    const src = data.sources || [];
    let html = mdToHtml(ans);
    if(src.length){
      const list = src.map(s=>`• ${escapeHtml(s)}`).join("<br>");
      html += `<div class="md" style="margin-top:.5rem;color:#6b7280;border-left:3px solid #d1d5db;padding-left:.6rem">
                 <strong>Sources</strong><br>${list}
               </div>`;
    }
    addBubble(html, "bot");
    
    // 이메일 전송 버튼 활성화
    if(emailInput.value.trim()) {
      sendEmailBtn.disabled = false;
    }
  }catch(e){
    hideTyping();
    addBubble(mdToHtml(`❌ 네트워크 오류: ${escapeHtml(e.message||e)}`), "bot");
  }finally{
    sendBtn.disabled = false;
  }
}

sendBtn.addEventListener("click", send);
input.addEventListener("keydown", (e)=>{
  if(e.key === "Enter" && !e.shiftKey){
    e.preventDefault(); send();
  }
});

// PDF 업로드 관련 함수들
function formatFileSize(bytes) {
  if (bytes === 0) return '0 Bytes';
  const k = 1024;
  const sizes = ['Bytes', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function updateFileList() {
  fileList.innerHTML = '';
  if (selectedFiles.length === 0) return;
  
  selectedFiles.forEach((file, index) => {
    const fileItem = document.createElement('div');
    fileItem.className = 'file-item';
    fileItem.innerHTML = `
      <span class="file-name">${file.name}</span>
      <span class="file-size">${formatFileSize(file.size)}</span>
      <button onclick="removeFile(${index})" style="background: none; border: none; color: #dc3545; cursor: pointer;">✕</button>
    `;
    fileList.appendChild(fileItem);
  });
  
  uploadBtn.disabled = selectedFiles.length === 0;
}

function removeFile(index) {
  selectedFiles.splice(index, 1);
  updateFileList();
}

function handleFileSelect(files) {
  console.log('handleFileSelect called with files:', files);
  selectedFiles = Array.from(files).filter(file => file.type === 'application/pdf');
  console.log('Filtered PDF files:', selectedFiles);
  updateFileList();
  
  if (selectedFiles.length > 0) {
    addBubble(`📄 ${selectedFiles.length}개의 PDF 파일이 선택되었습니다.`, "bot");
  } else {
    addBubble(`❌ PDF 파일이 선택되지 않았습니다. PDF 파일만 업로드할 수 있습니다.`, "bot");
  }
}

async function uploadFiles() {
  console.log('uploadFiles called with selectedFiles:', selectedFiles);
  if (selectedFiles.length === 0) {
    console.log('No files selected, returning');
    return;
  }
  
  const formData = new FormData();
  selectedFiles.forEach(file => {
    console.log('Adding file to FormData:', file.name, file.type, file.size);
    formData.append('files', file);
  });
  
  uploadBtn.disabled = true;
  uploadBtn.innerHTML = '<span class="loading"></span> 업로드 중...';
  
  try {
    console.log('Sending upload request to /api/upload');
    const response = await fetch('/api/upload', {
      method: 'POST',
      body: formData
    });
    
    console.log('Upload response status:', response.status);
    const data = await response.json();
    console.log('Upload response data:', data);
    
    if (response.ok) {
      addBubble(`✅ ${data.message}`, "bot");
      
      // 요약 표시
      if (data.summary) {
        const summaryDiv = document.createElement('div');
        summaryDiv.className = 'summary-section';
        summaryDiv.innerHTML = `
          <h4>📋 PDF 요약</h4>
          <div class="summary-content">${mdToHtml(data.summary)}</div>
        `;
        msgs.appendChild(summaryDiv);
        msgs.scrollTop = msgs.scrollHeight;
      }
      
      // 파일 목록 초기화
      selectedFiles = [];
      updateFileList();
    } else {
      addBubble(`❌ 오류: ${data.error}`, "bot");
    }
  } catch (error) {
    console.error('Upload error:', error);
    addBubble(`❌ 업로드 실패: ${error.message}`, "bot");
  } finally {
    uploadBtn.disabled = false;
    uploadBtn.innerHTML = '<span class="btn-icon">🚀</span> PDF 업로드 및 분석 시작';
  }
}

async function sendEmail() {
  const email = emailInput.value.trim();
  const query = currentQuery;
  
  if (!email) {
    addBubble('❌ 이메일 주소를 입력해주세요.', "bot");
    return;
  }
  
  if (!query) {
    addBubble('❌ 먼저 질문을 입력해주세요.', "bot");
    return;
  }
  
  sendEmailBtn.disabled = true;
  sendEmailBtn.innerHTML = '<span class="loading"></span> 전송 중...';
  
  try {
    const response = await fetch('/api/send-email', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, query })
    });
    
    const data = await response.json();
    
    if (response.ok) {
      addBubble(`✅ ${data.message}`, "bot");
    } else {
      addBubble(`❌ 오류: ${data.error}`, "bot");
    }
  } catch (error) {
    addBubble(`❌ 이메일 전송 실패: ${error.message}`, "bot");
  } finally {
    sendEmailBtn.disabled = false;
    sendEmailBtn.innerHTML = '📧 이메일 전송';
  }
}

// 이벤트 리스너들
console.log('Setting up event listeners...');
console.log('fileSelectBtn:', fileSelectBtn);
console.log('fileInput:', fileInput);
console.log('uploadBtn:', uploadBtn);

if (fileSelectBtn) {
    fileSelectBtn.addEventListener('click', (e) => {
        console.log('🔘 File select button clicked');
        
        // 이벤트 전파 중단 (부모 요소의 클릭 이벤트 방지)
        e.stopPropagation();
        e.preventDefault();
        
        console.log('🔘 Event propagation stopped');
        console.log('🔘 About to call fileInput.click()');
        
        if (fileInput) {
            try {
                fileInput.click();
                console.log('🔘 fileInput.click() called successfully');
            } catch (error) {
                console.error('🔘 Error calling fileInput.click():', error);
            }
        } else {
            console.error('❌ fileInput is null!');
        }
    });
} else {
    console.error('fileSelectBtn not found!');
}

if (fileInput) {
    fileInput.addEventListener('change', (e) => {
        console.log('File input changed:', e.target.files);
        handleFileSelect(e.target.files);
    });
} else {
    console.error('fileInput not found!');
}

if (uploadBtn) {
    uploadBtn.addEventListener('click', uploadFiles);
} else {
    console.error('uploadBtn not found!');
}

if (sendEmailBtn) {
    sendEmailBtn.addEventListener('click', sendEmail);
} else {
    console.error('sendEmailBtn not found!');
}

// 드래그 앤 드롭
uploadArea.addEventListener('dragover', (e) => {
  e.preventDefault();
  uploadArea.classList.add('dragover');
});

uploadArea.addEventListener('dragleave', () => {
  uploadArea.classList.remove('dragover');
});

uploadArea.addEventListener('drop', (e) => {
  e.preventDefault();
  uploadArea.classList.remove('dragover');
  handleFileSelect(e.dataTransfer.files);
});

uploadArea.addEventListener('click', (e) => {
  console.log('🎯 Upload area clicked');
  console.log('🎯 Click target:', e.target);
  console.log('🎯 Click target is fileSelectBtn:', e.target === fileSelectBtn);
  
  // 파일 선택 버튼을 클릭한 경우가 아니라면 파일 입력 열기
  if (e.target !== fileSelectBtn && !fileSelectBtn.contains(e.target)) {
    console.log('🎯 Not clicking on fileSelectBtn, opening file input');
    if (fileInput) {
      fileInput.click();
    }
  } else {
    console.log('🎯 Clicked on fileSelectBtn, ignoring uploadArea click');
  }
});

// 이메일 입력 감지
emailInput.addEventListener('input', () => {
  sendEmailBtn.disabled = !emailInput.value.trim() || !currentQuery;
});

resetBtn.addEventListener("click", async ()=>{
  // 서버에 알림(필요 시 세션 초기화 등 구현)
  try{ await fetch("/api/reset",{method:"POST"}); }catch(e){}
  msgs.innerHTML = `
    <div class="bubble bot">
      <div class="md">
        <p>안녕하세요! PDF 분석 AI 시스템입니다.</p>
        <p>1. 위에서 PDF 파일을 업로드하세요</p>
        <p>2. 아래에서 질문을 입력하세요</p>
        <p>3. 필요시 이메일로 결과를 받으세요</p>
      </div>
      <span class="time">${nowTime()}</span>
    </div>`;
  input.focus();
  
  // 파일 목록 초기화
  selectedFiles = [];
  updateFileList();
  currentQuery = "";
  emailInput.value = "";
  sendEmailBtn.disabled = true;
});
