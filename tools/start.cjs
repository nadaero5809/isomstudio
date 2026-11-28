const path=require('node:path');const {spawn}=require('node:child_process');const root=path.resolve(__dirname,'..');
const fallback=()=>{console.error('Electron unavailable; switching to local web mode.');const p=spawn(process.execPath,[path.join(root,'tools/start-web.cjs')],{cwd:root,stdio:'inherit',windowsHide:true});p.on('error',e=>{console.error(e.message);process.exit(1)});p.on('exit',(code,signal)=>process.exit(code??(signal?1:0)));};
try{const electron=require('electron');const child=spawn(electron,[root],{cwd:root,stdio:'inherit',windowsHide:true});let handled=false;
function fail(){if(handled)return;handled=true;if(!process.env.ISOM_HEADLESS&&!process.env.ISOM_NO_WEB_FALLBACK)fallback();else process.exit(1)}
child.on('error',fail);child.on('exit',(code,signal)=>{if(handled)return;if(code!==0||signal)fail();else process.exit(0)});
}catch(e){if(!process.env.ISOM_HEADLESS&&!process.env.ISOM_NO_WEB_FALLBACK)fallback();else{console.error(e.message);process.exit(1)}}
