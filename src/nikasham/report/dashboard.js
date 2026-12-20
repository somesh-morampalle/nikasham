(function(){
'use strict';
var D=JSON.parse(document.getElementById('report-data').textContent);
var S=D.summary,R=D.results,DOCS=D.meta.kind==='documents';
function h(tag,attrs){var e=document.createElement(tag);attrs=attrs||{};for(var k in attrs){if(k==='class')e.className=attrs[k];else if(k.slice(0,2)==='on')e.addEventListener(k.slice(2),attrs[k]);else e.setAttribute(k,attrs[k]);}
 for(var i=2;i<arguments.length;i++){var c=arguments[i];if(c==null||c===false)continue;e.appendChild(c.nodeType?c:document.createTextNode(String(c)));}return e;}
function chip(t,cls){return h('span',{class:'chip '+(cls||t)},t);}
function col(v){return v>=90?'var(--ok)':v>=70?'var(--warn)':'var(--bad)';}
function dl(name,mime,text){var a=h('a',{href:URL.createObjectURL(new Blob([text],{type:mime})),download:name});document.body.appendChild(a);a.click();a.remove();}
function csv(rows,cols){function q(v){v=v==null?'':String(v);return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v;}
 return [cols.join(',')].concat(rows.map(function(r){return cols.map(function(c){return q(r[c]);}).join(',');})).join('\n');}
var app=document.getElementById('app'),wrap=h('div',{class:'wrap'});app.appendChild(wrap);

/* header */
var dark=matchMedia('(prefers-color-scheme: dark)').matches;function setDark(){document.documentElement.classList.toggle('dark',dark);}setDark();
wrap.appendChild(h('header',{},
 h('div',{},h('h1',{},DOCS?'AI readiness report · ':'Data trust report · ',h('b',{},D.meta.dataset)),
  h('div',{class:'sub'},(DOCS?S.documents.toLocaleString()+' documents · '+S.chunks.toLocaleString()+' chunks · '+S.chunks_ready.toLocaleString()+' ready to index':S.rows.toLocaleString()+' rows × '+S.columns+' columns')+' · '+D.meta.generated+(D.meta.sampled?' · sample of '+D.meta.total_rows.toLocaleString()+' rows':'')+(D.meta.regions.length?' · subjects in '+D.meta.regions.join(', '):'')+(D.meta.storage_region?' · stored in '+D.meta.storage_region:''))),
 h('div',{class:'tools'},
  h('button',{class:'btn',onclick:function(){dl('report.json','application/json',JSON.stringify(D,null,2));}},'Download JSON'),
  h('button',{class:'btn',onclick:function(){var c=['rule_id','name','domain','pillar','severity','column','status','pass_rate','total','failed','message','policy'];dl('checks.csv','text/csv',csv(R,c));}},'Download test cases (CSV)'),
  h('button',{class:'btn',onclick:function(){window.print();}},'Print / PDF'),
  h('button',{class:'btn','aria-label':'Toggle dark mode',onclick:function(){dark=!dark;setDark();}},'Dark / light'))));

var tabs=[['overview','Overview'],['checks','Checks'],['quality','Quality'],['governance','Governance'],['privacy','Privacy & policies']];
if(R.some(function(r){return r.domain==='security';}))tabs.push(['security','Security']);
tabs.push(['data',DOCS?'Documents':'Data profile']);
if(D.charts&&Object.keys(D.charts).length)tabs.push(['charts','Charts']);
var tabbar=h('div',{class:'tabs',role:'tablist'}),panels={};
tabs.forEach(function(t,i){var b=h('button',{class:'tab',role:'tab',id:'t-'+t[0],'aria-selected':i===0?'true':'false','aria-controls':'p-'+t[0],onclick:function(){sel(t[0]);}},t[1]);tabbar.appendChild(b);
 var p=h('div',{class:'panel',role:'tabpanel',id:'p-'+t[0],'aria-labelledby':'t-'+t[0]});if(i)p.hidden=true;panels[t[0]]=p;});
wrap.appendChild(tabbar);tabs.forEach(function(t){wrap.appendChild(panels[t[0]]);});
tabbar.addEventListener('keydown',function(e){var ids=tabs.map(function(t){return t[0];}),cur=ids.indexOf(document.querySelector('.tab[aria-selected=true]').id.slice(2));
 if(e.key==='ArrowRight'||e.key==='ArrowLeft'){var n=ids[(cur+(e.key==='ArrowRight'?1:ids.length-1))%ids.length];sel(n);document.getElementById('t-'+n).focus();}});
function sel(id){tabs.forEach(function(t){var on=t[0]===id;document.getElementById('t-'+t[0]).setAttribute('aria-selected',on);panels[t[0]].hidden=!on;});}

/* generic sortable table with expandable rows */
function table(rows,cols,opt){opt=opt||{};var state={key:opt.sort||null,asc:true,limit:opt.limit||150};var box=h('div',{});
 function draw(){box.textContent='';var data=rows.slice();if(state.key){data.sort(function(a,b){var x=a[state.key],y=b[state.key];if(x==null)x='';if(y==null)y='';return (typeof x==='number'&&typeof y==='number'?x-y:String(x).localeCompare(String(y)))*(state.asc?1:-1);});}
  var thead=h('tr',{});cols.forEach(function(c){thead.appendChild(h('th',{scope:'col','aria-sort':state.key===c.k?(state.asc?'ascending':'descending'):'none'},h('button',{onclick:function(){if(state.key===c.k)state.asc=!state.asc;else{state.key=c.k;state.asc=true;}draw();}},c.t+(state.key===c.k?(state.asc?' ▲':' ▼'):''))));});
  var tb=h('tbody',{});data.slice(0,state.limit).forEach(function(r){var tr=h('tr',{class:opt.expand?'row':''});cols.forEach(function(c){var v=r[c.k],td=h('td',{class:c.cls||''});
    if(c.chip)td.appendChild(chip(v,c.chip(v)));else if(c.pct)td.textContent=(v*100).toFixed(1)+'%';else td.textContent=v==null?(c.empty||''):v;tr.appendChild(td);});
   tb.appendChild(tr);if(opt.expand){var ex=null;tr.tabIndex=0;var tog=function(){if(ex){ex.remove();ex=null;}else{ex=h('tr',{class:'exp'},h('td',{colspan:cols.length},opt.expand(r)));tr.after(ex);}};tr.addEventListener('click',tog);tr.addEventListener('keydown',function(e){if(e.key==='Enter')tog();});}});
  box.appendChild(h('div',{class:'tw'},h('table',{},h('caption',{class:'note',style:'text-align:left;padding:6px 12px'},(opt.caption||'')+' · '+data.length+' rows'),h('thead',{},thead),tb)));
  if(data.length>state.limit)box.appendChild(h('button',{class:'btn',style:'margin-top:8px',onclick:function(){state.limit+=200;draw();}},'Show more ('+(data.length-state.limit)+' left)'));}
 draw();return box;}
function details(r){var d=h('div',{});d.appendChild(h('div',{},r.message));if(r.reference)d.appendChild(h('div',{class:'note'},'Reference: '+r.reference));
 if(r.samples&&r.samples.length){d.appendChild(h('div',{class:'note'},'Example failing rows (personal data is hidden):'));var u=h('div',{});r.samples.forEach(function(s){u.appendChild(h('div',{},'row ',h('code',{},s.row),' → ',h('code',{},s.value)));});d.appendChild(u);}
 var cols=r.details&&(r.details.columns||r.details.missing||r.details.problems||r.details.undocumented);if(cols&&cols.length)d.appendChild(h('div',{class:'note'},'Affects: '+cols.slice(0,15).join(', ')));return d;}
var CK=[{k:'status',t:'Status',chip:function(v){return v;}},{k:'severity',t:'Severity',chip:function(v){return v;}},{k:'domain',t:'Area'},{k:'pillar',t:'Pillar'},{k:'name',t:'Check'},{k:'column',t:'Column'},{k:'pass_rate',t:'Pass rate',pct:true},{k:'message',t:'Result',cls:'m'}];
function checksView(list,cap){var box=h('div',{}),dom=h('select',{'aria-label':'Area'}),pil=h('select',{'aria-label':'Pillar'}),sev=h('select',{'aria-label':'Severity'}),st=h('select',{'aria-label':'Status'}),q=h('input',{type:'search',placeholder:'Search checks, columns, messages','aria-label':'Search'});
 function opts(sel,label,vals){sel.appendChild(h('option',{value:''},label));vals.forEach(function(v){sel.appendChild(h('option',{value:v},v));});}
 function uniq(k){var s={};list.forEach(function(r){if(r[k])s[r[k]]=1;});return Object.keys(s);}
 opts(dom,'All areas',uniq('domain'));opts(pil,'All pillars',uniq('pillar'));opts(sev,'All severities',['critical','high','medium','low']);opts(st,'All statuses',['FAIL','PASS']);
 var tbox=h('div',{});function go(){tbox.textContent='';var t=q.value.toLowerCase();var rows=list.filter(function(r){return (!dom.value||r.domain===dom.value)&&(!pil.value||r.pillar===pil.value)&&(!sev.value||r.severity===sev.value)&&(!st.value||r.status===st.value)&&(!t||(r.name+' '+(r.column||'')+' '+r.message).toLowerCase().indexOf(t)>-1);});
  tbox.appendChild(table(rows,CK,{expand:details,caption:cap,sort:'status'}));}
 [dom,pil,sev,st].forEach(function(s){s.addEventListener('change',go);});q.addEventListener('input',go);
 box.appendChild(h('div',{class:'filters'},dom,pil,sev,st,q));box.appendChild(tbox);go();return box;}

/* overview */
(function(){var p=panels.overview,sc=S.score;
 var ring=h('div',{},(function(){var ns='http://www.w3.org/2000/svg',s=document.createElementNS(ns,'svg');s.setAttribute('viewBox','0 0 120 120');s.setAttribute('width','150');s.setAttribute('height','150');s.setAttribute('role','img');s.setAttribute('aria-label','Overall score '+sc+' out of 100');
  var c=2*Math.PI*50;[['var(--chip)',c],[col(sc),c*sc/100]].forEach(function(a){var k=document.createElementNS(ns,'circle');k.setAttribute('cx',60);k.setAttribute('cy',60);k.setAttribute('r',50);k.setAttribute('fill','none');k.setAttribute('stroke',a[0]);k.setAttribute('stroke-width',12);k.setAttribute('stroke-linecap','round');k.setAttribute('stroke-dasharray',a[1]+' '+c);k.setAttribute('transform','rotate(-90 60 60)');s.appendChild(k);});
  var t=document.createElementNS(ns,'text');t.setAttribute('x',60);t.setAttribute('y',68);t.setAttribute('text-anchor','middle');t.setAttribute('font-size','28');t.setAttribute('font-weight','700');t.setAttribute('fill','currentColor');t.textContent=sc;s.appendChild(t);return s;})());
 var hero=h('div',{class:'card hero'},ring,h('div',{},h('h2',{},DOCS?'AI readiness score':'Overall trust score'),h('div',{style:'font-size:20px;font-weight:700'},S.passed?'No high or critical failures':'Needs attention: high or critical checks failed'),
  h('div',{class:'sub'},S.checks_passed+' of '+S.checks+' checks passed. Score weights failures by severity.')));
 var f=S.failed_by_severity;
 p.appendChild(h('div',{class:'grid g4'},hero,h('div',{class:'card kpi'},h('b',{},S.checks_failed),h('span',{},'checks failed')),h('div',{class:'card kpi'},h('b',{style:'color:'+(f.critical?'var(--bad)':'inherit')},f.critical),h('span',{},'critical failures')),h('div',{class:'card kpi'},h('b',{},S.pii_columns),h('span',{},DOCS?'documents with personal data':'personal-data columns found'))));
 function bars(title,obj){var c=h('div',{class:'card'},h('h2',{},title));var ks=Object.keys(obj);if(!ks.length)c.appendChild(h('div',{class:'note'},'Nothing to show.'));ks.forEach(function(k){c.appendChild(h('div',{class:'bar'},h('span',{class:'cap'},k),h('div',{class:'t'},h('i',{style:'width:'+obj[k]+'%;background:'+col(obj[k])})),h('b',{},obj[k])));});return c;}
 var pol={};D.policies.forEach(function(x){pol[x.policy]=x.score;});
 p.appendChild(h('div',{class:'grid g2',style:'margin-top:14px'},bars('Areas',S.by_domain),bars('Quality pillars',S.by_pillar)));
 p.appendChild(h('div',{class:'grid g2',style:'margin-top:14px'},bars('Policy packs',pol),h('div',{class:'card'},h('h2',{},'Worst failures first'),(function(){var w={critical:0,high:1,medium:2,low:3},bad=R.filter(function(r){return r.status==='FAIL';}).sort(function(a,b){return w[a.severity]-w[b.severity];}).slice(0,6),d=h('div',{});if(!bad.length)d.appendChild(h('div',{},'All checks pass.'));bad.forEach(function(r){d.appendChild(h('div',{class:'chk'},chip(r.severity),h('div',{},r.name,h('small',{},r.message))));});return d;})())));
})();
panels.checks.appendChild(checksView(R,'All checks (these are your test cases)'));
panels.quality.appendChild(checksView(R.filter(function(r){return r.domain==='quality';}),'Data quality checks'));
panels.governance.appendChild(checksView(R.filter(function(r){return r.domain==='governance';}),'Governance checks'));
if(panels.security)panels.security.appendChild(checksView(R.filter(function(r){return r.domain==='security';}),'Security checks: credentials and instructions aimed at AI'));
/* privacy */
(function(){var p=panels.privacy;
 p.appendChild(h('h2',{class:'note'},'Policy compliance'));
 if(!D.policies.length)p.appendChild(h('div',{class:'card'},'No policy packs were applied. Pass regions=["EU","IN"] or policies=["gdpr"] to nikasham.run().'));
 var g=h('div',{class:'grid g2'});D.policies.forEach(function(x){var pk=D.meta.packs.filter(function(k){return k.short===x.policy;})[0]||{};
  var c=h('div',{class:'card'},h('div',{class:'pol'},h('div',{},h('h3',{},x.name),h('p',{},x.reference)),chip(x.status)),h('div',{class:'note'},x.passed+' of '+x.checks+' checks passed · score '+x.score));
  R.filter(function(r){return r.policy&&pk.id===r.policy;}).forEach(function(r){c.appendChild(h('div',{class:'chk'},chip(r.status),h('div',{},r.name.replace(/^[^·]*· /,''),h('small',{},r.message+(r.reference?' ['+r.reference+']':'')))));});
  if(pk.notes)c.appendChild(h('div',{class:'note'},'Note: '+pk.notes));g.appendChild(c);});p.appendChild(g);
 p.appendChild(h('h2',{class:'note',style:'margin-top:18px'},'Personal data inventory'));
 if(DOCS)p.appendChild(table(D.pii,[{k:'column',t:'Document'},{k:'entity',t:'Type'},{k:'category',t:'Category'},{k:'special',t:'Sensitive'},{k:'chunks',t:'Chunks'},{k:'found',t:'Times found'},{k:'method',t:'Found by'}],{caption:'Found in the document text. Values are never shown',sort:'chunks'}));
 else p.appendChild(table(D.pii,[{k:'column',t:'Column'},{k:'entity',t:'Type'},{k:'category',t:'Category'},{k:'special',t:'Sensitive'},{k:'confidence',t:'Confidence'},{k:'method',t:'Found by'},{k:'protection',t:'Protection',empty:'none detected'}],{caption:'Detected from values and column names',sort:'confidence'}));
 p.appendChild(h('div',{class:'note'},'Detection is a best effort. Review the inventory and declare protections in metadata. Policy packs are starting points, not legal advice.'));
})();
if(DOCS)panels.data.appendChild(table(D.profile,[{k:'document',t:'Document'},{k:'type',t:'Type'},{k:'chunks',t:'Chunks'},{k:'owner',t:'Owner',empty:'none'},{k:'classification',t:'Label',empty:'none'},{k:'last_reviewed',t:'Reviewed'},{k:'personal_data',t:'Personal data'},{k:'ready_chunks',t:'Ready chunks'},{k:'status',t:'Status',cls:'m'}],{caption:'Document inventory (no document text is stored in this report)'}));
else panels.data.appendChild(table(D.profile,[{k:'column',t:'Column'},{k:'type',t:'Type'},{k:'null_pct',t:'Null %'},{k:'unique',t:'Distinct'},{k:'min',t:'Min'},{k:'max',t:'Max'},{k:'personal_data',t:'Personal data'},{k:'example',t:'Example'}],{caption:'Column profile'}));

/* charts: static SVGs drawn with matplotlib when it was installed at report time; their colours follow the page theme */
if(panels.charts){var grid=h('div',{class:'cgrid'});['overview','domains','pillars','policies','severity','nulls'].forEach(function(k){var c=D.charts[k];if(!c)return;
 var box=h('div',{class:'card chart'});box.appendChild(h('h2',{},c.title));var holder=h('div',{class:'svgbox'});holder.innerHTML=c.svg;box.appendChild(holder);if(k==='overview')box.style.gridColumn='1 / -1';grid.appendChild(box);});
 panels.charts.appendChild(grid);panels.charts.appendChild(h('div',{class:'note'},'Static charts drawn with matplotlib. Interactive views are on the other tabs.'));}
})();
