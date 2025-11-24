const $ = (s) => document.querySelector(s);
const msgs = $("#messages");
const input = $("#userInput");
const sendBtn = $("#sendBtn");
const resetBtn = $("#resetBtn");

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

resetBtn.addEventListener("click", async ()=>{
  // 서버에 알림(필요 시 세션 초기화 등 구현)
  try{ await fetch("/api/reset",{method:"POST"}); }catch(e){}
  msgs.innerHTML = `
    <div class="bubble bot">
      <div class="md">
        <p>안녕하세요! <strong>부산 관광 안내</strong> 챗봇입니다 ⏱️</p>
        <p><code>quit</code> 입력 시 종료됩니다.</p>
      </div>
      <span class="time">${nowTime()}</span>
    </div>`;
  input.focus();
});
