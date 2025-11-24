const chatEl = document.getElementById('chat');
const input = document.getElementById('msg');
const btn = document.getElementById('send');

function addMsg(text, who){
  const div = document.createElement('div');
  div.className = 'msg ' + (who === 'user' ? 'user' : 'bot');
  div.textContent = text;
  chatEl.appendChild(div);
  chatEl.scrollTop = chatEl.scrollHeight;
}

async function sendMessage(){
  const content = input.value.trim();
  if(!content) return;

  addMsg(content, 'user');
  input.value = '';
  btn.disabled = true;

  try{
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ content })
    });
    const data = await res.json();
    if (data.error){
      addMsg('에러: ' + data.error, 'bot');
    } else {
      addMsg(data.reply || '(응답 없음)', 'bot');
    }
  }catch(e){
    addMsg('에러 발생: ' + (e.message||e), 'bot');
  }finally{
    btn.disabled = false;
    input.focus();
  }
}

btn.addEventListener('click', sendMessage);
input.addEventListener('keydown', (e) => {
  if(e.key === 'Enter' && !e.shiftKey){
    e.preventDefault();
    sendMessage();
  }
});
