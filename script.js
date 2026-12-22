function editRow(b){const f=document.getElementById("entityForm");
 for(const k in b.dataset){if(f.elements[k])f.elements[k].value=b.dataset[k];}
 f.scrollIntoView({behavior:"smooth"});}
function resetForm(){const f=document.getElementById("entityForm");f.reset();f.elements["id"].value="";}
function markAll(v){document.querySelectorAll("input[type=radio][value="+v+"]").forEach(r=>r.checked=true);}
document.addEventListener("DOMContentLoaded",()=>{const m=document.getElementById("menuBtn");
 if(m)m.addEventListener("click",()=>document.getElementById("sidebar").classList.toggle("open"));});
