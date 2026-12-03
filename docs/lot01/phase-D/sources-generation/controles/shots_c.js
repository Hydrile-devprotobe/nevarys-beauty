const { chromium } = require('playwright');
const D=require('path').resolve(__dirname,'../../../phase-C/maquettes')+'/';
const S=(process.env.SHOTS_DIR||'/tmp/nx-shots');
require('fs').mkdirSync(S,{recursive:true});
const L=[['1-accueils.html','C1-M',390],['1-accueils.html','C2-M',390],['1-accueils.html','C3-M',390],['1-accueils.html','C4-M',390],['2-reservation.html','F-A',390],['2-reservation.html','F-B1',390],['2-reservation.html','F-B2',390],['2-reservation.html','F-C2',390],['3-suivi.html','B09',390],['4-workshop.html','W01',390],['5-equipe.html','E01',390],['6-affilies.html','A01',390],['7-systeme.html','S02',390],['7-systeme.html','S01',390],['1-accueils.html','C1-D',1280],['4-workshop.html','W02',1280]];
(async()=>{const b=await chromium.launch();
for(const [f,id,w] of L){const c=await b.newContext({viewport:{width:w===1280?1280:390,height:900}});const p=await c.newPage();await p.goto('file://'+D+f);await p.evaluate(()=>document.fonts.ready);await p.locator('#'+id).screenshot({path:S+id+'.png'});await c.close();}
await b.close();})();
