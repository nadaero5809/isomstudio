const path=require('node:path'),{spawn}=require('node:child_process'),{runtime}=require('./runtime.cjs');const rt=runtime();
const child=spawn(rt.python,[path.join(rt.root,'tools','launch_web.py'),...process.argv.slice(2)],{cwd:rt.root,stdio:'inherit',windowsHide:true,env:{...process.env,PYTHONUTF8:'1'}});
child.on('error',e=>{console.error(e.message);process.exitCode=1});child.on('exit',(code,signal)=>process.exit(code??(signal?1:0)));
