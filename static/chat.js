const messages = document.getElementById('messages');
const input = document.getElementById('input');
const sendBtn = document.getElementById('send');
const tbody = document.getElementById('task-body');

function addMsg(text, who='bot'){
  const div = document.createElement('div');
  div.className = 'msg ' + (who==='user'?'user':'bot');
  div.innerText = text;
  messages.appendChild(div);
  messages.scrollTop = messages.scrollHeight;
}

async function refreshTasks(){
  const r = await fetch('/api/tasks');
  const data = await r.json();
  tbody.innerHTML = '';
  data.tasks.forEach((t, i)=>{
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${i+1}</td>
      <td>${t.responsible??''}</td>
      <td>${t.task}</td>
      <td>${t.eta??''}</td>
      <td>${t.status}</td>`;
    tbody.appendChild(tr);
  });
}

sendBtn.onclick = async ()=>{
  const text = input.value.trim();
  if(!text) return;
  addMsg(text,'user');
  input.value='';
  const r = await fetch('/api/chat', {
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body: JSON.stringify({message:text})
  });
  const data = await r.json();
  addMsg(data.reply,'bot');
  refreshTasks();
};

document.getElementById('btn-csv').onclick = ()=>window.open('/api/export_csv','_blank');
document.getElementById('btn-ics').onclick = ()=>window.open('/api/export_ics','_blank');
document.getElementById('btn-clear').onclick = async ()=>{
  await fetch('/api/clear',{method:'POST'});
  refreshTasks();
  addMsg('Cleared all tasks.','bot');
};

window.addEventListener('load', async ()=>{
  addMsg('Hi! I’m your Meeting→Action Agent. Try: "add: Riya to send invoice by Monday" or paste a transcript.');
  await refreshTasks();
});
