#!/usr/bin/env node
/* svg2png.cjs — 把站点抓回的 SVG（含 Svelte 模板语法）展开并栅格化为 2× PNG
 * 用法: node svg2png.cjs <dir|file...> [--scale 2] [--bg #ffffff]
 * 依赖: sharp（优先 DSH 内置 node_modules，再回落本机）
 */
const fs=require('fs'), path=require('path');
function loadSharp(){
  const cands=[
    'E:/deepseek harness/resources/app/dsh/node_modules/sharp',
    path.join(process.env.APPDATA||'','npm/node_modules/sharp'),
    'sharp'
  ];
  for(const c of cands){ try{ return require(c); }catch(e){} }
  throw new Error('sharp not found; install with: npm i -g sharp');
}
const sharp=loadSharp();
const args=process.argv.slice(2);
const files=[], opts={scale:2,bg:'#ffffff'};
for(let i=0;i<args.length;i++){
  if(args[i]==='--scale') opts.scale=Number(args[++i]);
  else if(args[i]==='--bg') opts.bg=args[++i];
  else files.push(args[i]);
}
if(!files.length){ console.error('usage: node svg2png.cjs <dir|file...> [--scale 2] [--bg #ffffff]'); process.exit(2); }

function findClose(src,oi){
  let d=0,i=oi;
  while(i<src.length){
    const c=src[i];
    if(c==='\u0060'){ i++; while(i<src.length){ if(src[i]==='\\'){i+=2;continue;} if(src[i]==='\u0060'){i++;break;} if(src[i]==='$'&&src[i+1]==='{'){i=findClose(src,i+1)+1;continue;} i++; } continue; }
    if(c==='"'||c==="'"){ const q=c; i++; while(i<src.length){ if(src[i]==='\\'){i+=2;continue;} if(src[i]===q){i++;break;} i++; } continue; }
    if(c==='{'){d++;i++;continue;}
    if(c==='}'){d--;if(d===0)return i;i++;continue;}
    i++;
  }
  return -1;
}
function findEachEnd(src,start){
  let d=0,i=start;
  while(i<src.length){
    if(src.startsWith('{#each',i)){d++;i+=6;continue;}
    if(src.startsWith('{/each}',i)){d--;if(d===0)return i;i+=7;continue;}
    if(src[i]==='{'){const e=findClose(src,i);i=e<0?i+1:e+1;continue;}
    i++;
  }
  return -1;
}
function ev(expr,scope){ try{ return Function(...Object.keys(scope),'return ('+expr+')')(...Object.values(scope)); }catch(e){ return ''; } }
function esc(v){ return String(v==null?'':v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;'); }

function findIfEnd(src,start){
  let d=0,i=start;
  while(i<src.length){
    if(src.startsWith('{#if',i)){d++;i+=4;continue;}
    if(src.startsWith('{/if}',i)){d--;if(d===0)return i;i+=5;continue;}
    if(src[i]==='{'){const e=findClose(src,i);i=e<0?i+1:e+1;continue;}
    i++;
  }
  return -1;
}
function expandIf(src,scope){
  let out='',i=0,g=0;
  while(i<src.length){
    if(src.startsWith('{#if',i)&&g++<300){
      const cEnd=findClose(src,i), cond=src.slice(i+4,cEnd).trim(), eEnd=findIfEnd(src,i);
      if(eEnd<0){ out+=src.slice(i); break; }
      const inner=src.slice(cEnd+1,eEnd);
      const elseAt=inner.indexOf('{:else}');
      const thenPart=elseAt<0?inner:inner.slice(0,elseAt);
      const elsePart=elseAt<0?'':inner.slice(elseAt+7);
      let truthy=false; try{ truthy=!!Function(...Object.keys(scope),'return ('+cond+')')(...Object.values(scope)); }catch(e){}
      out+=expandVars(expandIf(truthy?thenPart:elsePart,scope),scope);
      i=eEnd+5; continue;
    }
    out+=src[i]; i++;
  }
  return out;
}

function expandEach(src){
  let out='',i=0,g=0;
  while(i<src.length){
    if(src.startsWith('{#each',i)&&g++<300){
      const hEnd=findClose(src,i), hdr=src.slice(i+6,hEnd).trim(), eEnd=findEachEnd(src,i);
      if(eEnd<0){ out+=src.slice(i); break; }
      const body=src.slice(hEnd+1,eEnd), m=/^([\s\S]*?)\s+as\s+(\w+)(?:\s*,\s*(\w+))?$/.exec(hdr);
      const arrSrc=m?m[1]:'[]', vN=m?m[2]:'x', iN=m?m[3]:null;
      let arr=[]; try{ arr=Function('return ('+arrSrc+')')(); }catch(e){}
      arr.forEach((item,idx)=>{ const sc={[vN]:item}; if(iN) sc[iN]=idx; out+=expandVars(expandIf(expandEach(body),sc),sc); });
      i=eEnd+7; continue;
    }
    out+=src[i]; i++;
  }
  return out;
}
function expandVars(src,scope){
  let out='',i=0;
  while(i<src.length){
    if(src[i]==='{'&&!src.startsWith('{#',i)&&!src.startsWith('{/',i)){
      const e=findClose(src,i);
      if(e<0){ out+=src[i]; i++; continue; }
      const v=ev(src.slice(i+1,e).trim(),scope);
      const prev=out.replace(/\s+$/,'');
      out+= /=$/.test(prev) ? '"'+esc(v)+'"' : esc(v);
      i=e+1; continue;
    }
    out+=src[i]; i++;
  }
  return out;
}
(async()=>{
  const list=[];
  for(const f of files){
    const st=fs.statSync(f);
    if(st.isDirectory()) fs.readdirSync(f).filter(x=>/\.svg$/i.test(x)&&!/\.render\.svg$/i.test(x)).forEach(x=>list.push(path.join(f,x)));
    else list.push(f);
  }
  let ok=0,fail=0;
  for(const p of list){
    const base=p.replace(/\.svg$/i,'');
    try{
      let svg=fs.readFileSync(p,'utf8');
      svg=expandVars(expandIf(expandEach(svg),{}),{});
      const vb=/viewBox="([\d.\s-]+)"/.exec(svg);
      if(!vb) throw new Error('no viewBox');
      const n=vb[1].trim().split(/\s+/).map(Number);
      const W=Math.round(n[2]*opts.scale), H=Math.round(n[3]*opts.scale);
      svg=svg.replace(/width="100%"/,'width="'+W+'" height="'+H+'"').replace(/currentColor/g,'#0f172a');
      if(!/xmlns=/.test(svg)) svg=svg.replace('<svg','<svg xmlns="http://www.w3.org/2000/svg"');
      fs.writeFileSync(base+'.render.svg',svg,'utf8'); // 展开后的中间件，便于排查
      const info=await sharp(Buffer.from(svg),{density:72}).resize(W,H,{fit:'fill'})
        .flatten({background:opts.bg}).png({compressionLevel:9}).toFile(base+'.png');
      const residual=/\{#each|\{[/#]/.test(svg);
      console.log('OK  '+path.basename(base)+'.png  '+info.width+'x'+info.height+'  '+info.size+'B'+(residual?'  [RESIDUAL TEMPLATE]':''));
      ok++;
    }catch(e){ console.log('ERR '+path.basename(p)+'  '+(e.message||'').slice(0,120)); fail++; }
  }
  console.log('--\nok='+ok+' fail='+fail);
  process.exit(fail?1:0);
})();
