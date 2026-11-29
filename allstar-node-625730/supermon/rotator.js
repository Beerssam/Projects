(function(){var e=document.getElementById('rotator-text');if(!e)return;var d=null;
function t(n){if(n===6)return new Date().toLocaleString('en-US',{weekday:'short',month:'short',day:'numeric',year:'numeric',hour:'numeric',minute:'2-digit',timeZoneName:'short'});if(!d)return 'Loading node info...';
if(n===0)return d.nodes?('Node 625730: '+d.nodes.count+' connected -- '+d.nodes.nodes.join(', ')+(d.nodes.source==='hub'?' (via hub)':'')):'Node 625730 connections: unavailable';
if(n===1)return d.ai?("Hub AI: "+d.ai.status+" -- last reply "+d.ai.last_reply):"Hub AI status: unavailable";
if(n===2)return d.fleet?("Fleet: "+d.fleet.up+"/"+d.fleet.total+" monitors up"):"Fleet status: unavailable";
if(n===3)return d.solar?('Solar: SFI '+d.solar.sfi+' -- A-index '+d.solar.a+' -- K-index '+d.solar.k+' -- best HF: '+d.solar.best_hf):'Solar/propagation: unavailable';
if(n===4){if(!d.aircraft)return 'Aircraft overhead: unavailable';var a=d.aircraft.nearest||{};var s='Aircraft overhead: '+d.aircraft.count;var id=a.callsign||a.reg||a.hex;if(id){s+=' -- nearest: '+id;if(a.type)s+=' '+a.type;s+=', '+Math.round(a.dst)+' mi, '+Number(a.alt).toLocaleString('en-US')+' ft';}return s;}
if(n===5)return d.weather?('Shawnee weather: '+d.weather.now.name+' '+d.weather.now.temp+'F, '+d.weather.now.short+' -- '+d.weather.next.name+' '+d.weather.next.temp+'F, '+d.weather.next.short):'Shawnee weather: unavailable';
return '';}
function s(){var h='';for(var n=0;n<7;n++)h+='<span class="rot-item">'+t(n)+'</span> '+String.fromCharCode(8226)+' ';e.innerHTML=h+h;}
function f(){fetch('rotator-data.php?x='+Date.now()).then(function(r){return r.json();}).then(function(j){d=j;s();}).catch(function(){d=null;s();});}
f();setInterval(f,60000);s();})();
