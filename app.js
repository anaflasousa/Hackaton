/* ===== DADOS (contrato JSON: troque por localStorage/motor da Pessoa 1) ===== */
const estab={nome:"Padaria Exemplo – Parnamirim",tipo:"Padaria",area:80};
let equip=[
{nome:"Forno elétrico",w:3000,q:1,h:6,d:26,tipo:"forno"},
{nome:"Ar-condicionado",w:1200,q:1,h:8,d:26,tipo:"ac"},
{nome:"Refrigerador vitrine",w:250,q:2,h:10,d:30,tipo:"refrig"},
{nome:"Freezer",w:200,q:1,h:12,d:30,tipo:"refrig"},
{nome:"Lâmpadas fluorescentes",w:40,q:20,h:10,d:26,tipo:"led"},
{nome:"Computador e caixa",w:150,q:2,h:10,d:26,tipo:"outro"},
{nome:"Batedeira",w:500,q:1,h:3,d:26,tipo:"outro"}];
let contas=[{m:"Jul",kwh:1010,v:960},{m:"Ago",kwh:1040,v:995},{m:"Set",kwh:1080,v:1040},{m:"Out",kwh:1100,v:1075},{m:"Nov",kwh:1150,v:1130},{m:"Dez",kwh:1290,v:1285}];
/* ===== MOTOR (cálculos simples; Pessoa 1 pode substituir) ===== */
const kwhEq=e=>e.w*e.q*e.h*e.d/1000;
const totEst=()=>equip.reduce((s,e)=>s+kwhEq(e),0);
const tarifa=()=>{const k=contas.reduce((s,c)=>s+c.kwh,0);return k?contas.reduce((s,c)=>s+c.v,0)/k:0};
function previsao(){const n=contas.length;if(n<3)return null;const xs=contas.map((_,i)=>i),ys=contas.map(c=>c.kwh);
const mx=xs.reduce((a,b)=>a+b)/n,my=ys.reduce((a,b)=>a+b)/n;
let sxy=0,sxx=0;xs.forEach((x,i)=>{sxy+=(x-mx)*(ys[i]-my);sxx+=(x-mx)**2});
const b=sxy/sxx,a=my-b*mx,f=x=>a+b*x;
const sd=Math.sqrt(ys.reduce((s,y,i)=>s+(y-f(i))**2,0)/Math.max(1,n-2));
const p=f(n),m=Math.max(1.5*sd,p*0.03);return{p,lo:p-m,hi:p+m}}
/* premissas explícitas das recomendações */
const PREM={led:{red:.5,custoUn:25,txt:"Trocar por LED (premissa: potência cai 50%; R$ 25 por lâmpada)"},
ac:{red:.08,custoUn:0,txt:"Limpar filtros e fazer manutenção (premissa: melhora de 8%)"},
refrig:{red:.06,custoUn:0,txt:"Revisar vedação e temperatura (premissa: melhora de 6%)"},
forno:{red:.10,custoUn:0,txt:"Pré-aquecer só quando necessário (premissa: 10% menos tempo ligado)"}};
function oportunidades(){const t=tarifa(),r=[];
equip.forEach(e=>{const p=PREM[e.tipo];if(!p)return;const kw=kwhEq(e)*p.red,eco=kw*t,inv=p.custoUn*e.q;
r.push({nome:e.nome,acao:p.txt,eco,inv,ret:inv>0&&eco>0?inv/eco:0,conf:e.tipo==="led"?"Alta":e.tipo==="forno"?"Média":"Baixa",fac:inv===0?"Fácil":"Média"})});return r}
/* ===== UTIL ===== */
const $=s=>document.querySelector(s);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const R=v=>"R$ "+v.toLocaleString("pt-BR",{minimumFractionDigits:2,maximumFractionDigits:2});
const K=v=>v.toLocaleString("pt-BR",{maximumFractionDigits:0})+" kWh";
const tagc=c=>c==="Alta"?"":c==="Média"?"m":"b";
/* ===== NAVEGAÇÃO ===== */
const tabs=[["geral","Visão geral"],["equip","Meus equipamentos"],["hist","Histórico e contas"],["diag","Diagnóstico"],["sim","Simulador"]];
$("#est").textContent=estab.nome+" · "+estab.tipo+" · "+estab.area+" m²";
$("#nav").innerHTML=tabs.map((t,i)=>`<button role="tab" id="b-${t[0]}" aria-selected="${i==0}" aria-controls="t-${t[0]}" data-t="${t[0]}">${t[1]}</button>`).join("");
$("#nav").addEventListener("click",e=>{const b=e.target.closest("button");if(b)go(b.dataset.t)});
$("#nav").addEventListener("keydown",e=>{const bs=[...document.querySelectorAll("#nav button")],i=bs.indexOf(document.activeElement);
if(i<0)return;let j=e.key==="ArrowRight"?i+1:e.key==="ArrowLeft"?i-1:-1;if(j<0&&e.key!=="ArrowLeft")return;j=(j+bs.length)%bs.length;bs[j].focus();go(bs[j].dataset.t)});
function go(t){tabs.forEach(x=>{$("#t-"+x[0]).hidden=x[0]!==t;$("#b-"+x[0]).setAttribute("aria-selected",x[0]===t)});render()}
/* ===== GRÁFICOS ===== */
function bars(){const T=totEst();return [...equip].sort((a,b)=>kwhEq(b)-kwhEq(a)).map(e=>{const k=kwhEq(e),p=T?k/T*100:0;
return `<div class="bar"><span class="n">${esc(e.nome)}</span><span class="t"><i style="width:${p}%"></i></span><span class="v">${p.toFixed(0)}% · ${k.toFixed(0)}</span></div>`}).join("")}
function linha(){const p=previsao(),W=640,H=230,L=44,B=28,n=contas.length+(p?1:0);
const vals=contas.map(c=>c.kwh).concat(p?[p.lo,p.hi]:[]);const mn=Math.min(...vals)*.95,mx=Math.max(...vals)*1.05;
const X=i=>L+i*(W-L-12)/Math.max(1,n-1),Y=v=>H-B-(v-mn)/(mx-mn)*(H-B-12);
let s=`<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Gráfico de consumo mensal em kWh${p?' com previsão e faixa de incerteza':''}">`;
for(let g=0;g<4;g++){const v=mn+(mx-mn)*g/3;s+=`<line x1="${L}" x2="${W-8}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--br)"/><text x="4" y="${Y(v)+4}">${v.toFixed(0)}</text>`}
s+=`<polyline fill="none" stroke="var(--ac)" stroke-width="3" points="${contas.map((c,i)=>X(i)+","+Y(c.kwh)).join(" ")}"/>`;
contas.forEach((c,i)=>s+=`<circle cx="${X(i)}" cy="${Y(c.kwh)}" r="4" fill="var(--ac)"/><text x="${X(i)-10}" y="${H-8}">${esc(c.m)}</text>`);
if(p){const i=contas.length,l=contas.length-1;
s+=`<polygon fill="var(--wa)" opacity=".25" points="${X(l)},${Y(contas[l].kwh)} ${X(i)},${Y(p.hi)} ${X(i)},${Y(p.lo)}"/><line x1="${X(l)}" y1="${Y(contas[l].kwh)}" x2="${X(i)}" y2="${Y(p.p)}" stroke="var(--wa)" stroke-width="3" stroke-dasharray="6 4"/><circle cx="${X(i)}" cy="${Y(p.p)}" r="5" fill="var(--wa)"/><text x="${X(i)-12}" y="${H-8}">Prev.</text>`}
return s+"</svg>"}
/* ===== TELAS ===== */
function rGeral(){const T=totEst(),c=contas[contas.length-1],p=previsao(),ant=contas[contas.length-2],var_=ant?(c.kwh/ant.kwh-1)*100:0,A=alertas();
$("#t-geral").innerHTML=`<div class="grid">
<div class="card"><div class="mu">Consumo da última conta</div><div class="big">${K(c.kwh)}</div><div class="mu">${var_>=0?"+":""}${var_.toFixed(1)}% vs mês anterior</div></div>
<div class="card"><div class="mu">Gasto da última conta</div><div class="big">${R(c.v)}</div><div class="mu">Tarifa efetiva média: ${R(tarifa())}/kWh</div></div>
<div class="card"><div class="mu">Consumo estimado pelos equipamentos</div><div class="big">${K(T)}</div><div class="mu">Estimativa por potência × tempo de uso</div></div>
<div class="card"><div class="mu">Previsão do próximo mês</div><div class="big">${p?K(p.p):"–"}</div><div class="mu">${p?"Faixa provável: "+K(p.lo)+" a "+K(p.hi):"Cadastre ao menos 3 meses"}</div></div></div>
<div class="card"><h2>Alertas (${A.length})</h2>${A.slice(0,3).map(alertHtml).join("")||'<p class="mu">Nenhum alerta no momento.</p>'}<p class="mu">Veja detalhes na aba Diagnóstico.</p></div>
<div class="card"><h2>Participação no consumo estimado</h2>${bars()}</div>`}
function rEquip(){const T=totEst();
$("#t-equip").innerHTML=`<div class="card"><h2>Adicionar equipamento</h2><form class="form" id="fe">
<div><label for="n">Nome</label><input id="n" required></div><div><label for="w">Potência (W)</label><input id="w" type="number" min="1" required></div>
<div><label for="q">Quantidade</label><input id="q" type="number" min="1" value="1" required></div><div><label for="h">Horas por dia</label><input id="h" type="number" min="0" max="24" step="0.5" required></div>
<div><label for="d">Dias por mês</label><input id="d" type="number" min="1" max="31" value="26" required></div>
<div><label for="ti">Tipo</label><select id="ti"><option value="outro">Outro</option><option value="led">Iluminação</option><option value="ac">Ar-condicionado</option><option value="refrig">Refrigeração</option><option value="forno">Forno</option></select></div>
<button class="btn" type="submit">Adicionar</button></form></div>
<div class="card scroll"><h2>Inventário</h2><table><caption class="mu" style="text-align:left">Consumo = potência × quantidade × horas × dias ÷ 1000</caption><thead><tr><th>Equipamento</th><th>W</th><th>Qtd</th><th>h/dia</th><th>dias</th><th>kWh/mês</th><th>%</th><th></th></tr></thead><tbody>
${equip.map((e,i)=>`<tr><td>${esc(e.nome)}</td><td>${e.w}</td><td>${e.q}</td><td>${e.h}</td><td>${e.d}</td><td>${kwhEq(e).toFixed(0)}</td><td>${(kwhEq(e)/T*100).toFixed(0)}%</td><td><button class="btn sec" data-del="${i}" aria-label="Remover ${esc(e.nome)}">Remover</button></td></tr>`).join("")}
</tbody><tfoot><tr><th colspan="5">Total estimado</th><th>${T.toFixed(0)}</th><th>100%</th><th></th></tr></tfoot></table>
<p class="note">Ar-condicionado e refrigeradores variam durante o uso. Potência nominal × tempo é uma estimativa.</p></div>`;
$("#fe").onsubmit=ev=>{ev.preventDefault();equip.push({nome:$("#n").value.trim(),w:+$("#w").value,q:+$("#q").value,h:+$("#h").value,d:+$("#d").value,tipo:$("#ti").value});rEquip()};
document.querySelectorAll("[data-del]").forEach(b=>b.onclick=()=>{equip.splice(+b.dataset.del,1);rEquip()})}
function rHist(){const p=previsao();
$("#t-hist").innerHTML=`<div class="card"><h2>Registrar conta mensal</h2><p class="mu">Informe só o consumo em kWh e o valor pago. Não envie dados pessoais da fatura.</p><form class="form" id="fc">
<div><label for="cm">Mês</label><input id="cm" required maxlength="8" placeholder="Jan"></div><div><label for="ck">Consumo (kWh)</label><input id="ck" type="number" min="1" required></div>
<div><label for="cv">Valor pago (R$)</label><input id="cv" type="number" min="1" step="0.01" required></div><button class="btn" type="submit">Adicionar</button></form></div>
<div class="card"><h2>Consumo mensal e previsão</h2>${linha()}<p class="mu">${p?"Linha tracejada: projeção linear do próximo mês ("+K(p.p)+"). A faixa laranja mostra a incerteza. É uma projeção do passado, não uma garantia.":"Cadastre 3 ou mais meses para ver a previsão."}</p></div>
<div class="card scroll"><h2>Contas</h2><table><thead><tr><th>Mês</th><th>kWh</th><th>Valor</th><th>Tarifa efetiva</th><th>Variação</th><th></th></tr></thead><tbody>
${contas.map((c,i)=>{const v=i?(c.kwh/contas[i-1].kwh-1)*100:null;return `<tr><td>${esc(c.m)}</td><td>${c.kwh}</td><td>${R(c.v)}</td><td>${R(c.v/c.kwh)}</td><td>${v===null?"–":(v>=0?"+":"")+v.toFixed(1)+"%"}</td><td><button class="btn sec" data-dc="${i}" aria-label="Remover ${esc(c.m)}">Remover</button></td></tr>`}).join("")}</tbody></table>
<p class="note">O valor total inclui impostos, bandeiras e outras cobranças; por isso a tarifa efetiva é maior que a tarifa só de energia.</p></div>`;
$("#fc").onsubmit=ev=>{ev.preventDefault();contas.push({m:$("#cm").value.trim(),kwh:+$("#ck").value,v:+$("#cv").value});rHist()};
document.querySelectorAll("[data-dc]").forEach(b=>b.onclick=()=>{contas.splice(+b.dataset.dc,1);rHist()})}
function alertas(){const A=[],T=totEst(),c=contas[contas.length-1],a=contas[contas.length-2];
if(a){const v=(c.kwh/a.kwh-1)*100;if(Math.abs(v)>=10)A.push({t:`Consumo ${v>0?"aumentou":"diminuiu"} ${Math.abs(v).toFixed(0)}% em relação ao mês anterior`,d:"Verifique se houve mudança de horário, novos equipamentos ou falha em refrigeração e climatização. Com contas mensais não é possível saber em qual horário o consumo ocorreu.",c:"Média"})}
const df=(T/c.kwh-1)*100;
if(df<-15)A.push({t:`Os equipamentos cadastrados explicam só ${(T/c.kwh*100).toFixed(0)}% da conta`,d:"Pode haver equipamento não cadastrado ou uso maior que o informado. Revise o inventário.",c:"Média"});
else if(df>15)A.push({t:`A estimativa dos equipamentos está ${df.toFixed(0)}% acima da conta real`,d:"As horas de uso informadas podem estar altas, ou os aparelhos funcionam em parte do tempo (ex.: compressores).",c:"Média"});
else A.push({t:"Inventário e conta real estão próximos",d:"A diferença é menor que 15%, então as estimativas por equipamento tendem a ser mais confiáveis.",c:"Alta",info:1});
equip.forEach(e=>{const s=kwhEq(e)/T*100;if(s>=30)A.push({t:`${e.nome} representa ${s.toFixed(0)}% do consumo estimado`,d:"É o item de maior peso. Ajustes de uso ou eficiência aqui têm mais efeito.",c:"Média"})});
const led=equip.find(e=>e.tipo==="led");if(led)A.push({t:"Possível oportunidade: iluminação",d:`${led.nome} pode ser candidata à troca por LED. Confirme o tipo de lâmpada instalada.`,c:"Alta"});
return A}
const alertHtml=a=>`<div class="alert ${a.info?"info":""}"><strong>${a.info?"":"Possível oportunidade: "}${esc(a.t)}</strong><br>${esc(a.d)} <span class="tag ${tagc(a.c)}">Confiança ${a.c.toLowerCase()}</span></div>`;
let crit="eco";
function rDiag(){const T=totEst(),c=contas[contas.length-1],o=oportunidades();
o.sort((x,y)=>crit==="eco"?y.eco-x.eco:crit==="inv"?x.inv-y.inv:(x.ret||0)-(y.ret||0));
$("#t-diag").innerHTML=`<div class="card"><h2>Inventário × conta real</h2><div class="grid"><div><div class="mu">Estimado (equipamentos)</div><div class="big">${K(T)}</div></div><div><div class="mu">Real (última conta)</div><div class="big">${K(c.kwh)}</div></div><div><div class="mu">Diferença</div><div class="big">${((T/c.kwh-1)*100).toFixed(0)}%</div></div></div></div>
<div class="card"><h2>Alertas e possíveis oportunidades</h2>${alertas().map(alertHtml).join("")}<p class="note">O sistema indica situações que merecem atenção. Não afirma desperdício com certeza.</p></div>
<div class="card scroll"><h2>Plano de ação: por onde começar</h2><label for="cr">Ordenar por</label><select id="cr" style="max-width:260px"><option value="eco">Maior economia</option><option value="inv">Menor investimento</option><option value="ret">Menor tempo de retorno</option></select>
<table><thead><tr><th>Equipamento</th><th>Ação sugerida</th><th>Economia/mês</th><th>Investimento</th><th>Retorno</th><th>Confiança</th></tr></thead><tbody>
${o.map(x=>`<tr><td>${esc(x.nome)}</td><td>${esc(x.acao)}</td><td class="save">${R(x.eco)}</td><td>${R(x.inv)}</td><td>${x.inv===0?"Imediato":x.ret?x.ret.toFixed(1)+" meses":"–"}</td><td><span class="tag ${tagc(x.conf)}">${x.conf}</span></td></tr>`).join("")}</tbody></table>
<p class="note">Economias calculadas com a tarifa efetiva (${R(tarifa())}/kWh) e as premissas descritas em cada ação. São estimativas.</p></div>`;
$("#cr").value=crit;$("#cr").onchange=e=>{crit=e.target.value;rDiag()}}
let simSel=0;
function rSim(){if(simSel>=equip.length)simSel=0;const e=equip[simSel],t=tarifa();
$("#t-sim").innerHTML=`<div class="card"><h2>Simular uma mudança</h2><div class="form">
<div><label for="se">Equipamento</label><select id="se">${equip.map((x,i)=>`<option value="${i}" ${i===simSel?"selected":""}>${esc(x.nome)}</option>`).join("")}</select></div>
<div><label for="sw">Nova potência por unidade (W)</label><input id="sw" type="number" min="0" value="${e.w}"></div>
<div><label for="sh">Novas horas por dia</label><input id="sh" type="number" min="0" max="24" step="0.5" value="${e.h}"></div>
<div><label for="si">Custo da mudança (R$)</label><input id="si" type="number" min="0" value="0"></div></div></div><div id="sr"></div>`;
const calc=()=>{const nw=+$("#sw").value,nh=+$("#sh").value,inv=+$("#si").value,k0=kwhEq(e),k1=nw*e.q*nh*e.d/1000,dk=k0-k1,eco=dk*t;
$("#sr").innerHTML=`<div class="cmp"><div class="card"><h2>Cenário atual</h2><div class="big">${K(k0)}</div><div>${R(k0*t)}/mês</div></div><div class="card"><h2>Cenário hipotético</h2><div class="big">${K(k1)}</div><div>${R(k1*t)}/mês</div></div></div>
<div class="card"><h2>Diferença estimada</h2><p class="big save">${dk>=0?"Economia":"Aumento"} de ${R(Math.abs(eco))}/mês (${K(Math.abs(dk))})</p>
<p>${dk>0&&inv>0?`Retorno do investimento em cerca de ${(inv/eco).toFixed(1)} meses.`:dk>0?"Sem custo informado: retorno imediato.":""}</p><p class="mu">Usa a tarifa efetiva de ${R(t)}/kWh e o consumo por potência nominal × tempo.</p></div>`};
["sw","sh","si"].forEach(i=>$("#"+i).oninput=calc);
$("#se").onchange=ev=>{simSel=+ev.target.value;rSim()};calc()}
function render(){const t=(tabs.find(x=>!$("#t-"+x[0]).hidden)||tabs[0])[0];({geral:rGeral,equip:rEquip,hist:rHist,diag:rDiag,sim:rSim})[t]()}
render();