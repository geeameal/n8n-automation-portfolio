// Build prepends ASSETS and SOURCE_CATALOG. Worker retrieves only public, preset ATS GET endpoints.
const MAX_BYTES=4*1024*1024,MAX_JOBS=150;
const headers={"X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer","Cache-Control":"no-store","Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"};
function json(data,status=200){return new Response(JSON.stringify(data),{status,headers:{...headers,"Content-Type":"application/json; charset=utf-8"}})}
function htmlText(raw){
 const decode=s=>s.replace(/&(?:amp|lt|gt|quot|apos|nbsp|#39|#x[0-9a-f]+|#[0-9]+);/gi,m=>{const known={"&amp;":"&","&lt;":"<","&gt;":">","&quot;":"\"","&apos;":"'","&nbsp;":" ","&#39;":"'"};if(known[m.toLowerCase()]!==undefined)return known[m.toLowerCase()];const n=m[2]?.toLowerCase()==="x"?parseInt(m.slice(3,-1),16):parseInt(m.slice(2,-1),10);return Number.isInteger(n)&&n>0&&n<=0x10ffff?String.fromCodePoint(n):" "});
 return decode(decode(String(raw||"").slice(0,100000)).replace(/<(script|style)\b[^>]*>[\s\S]*?<\/\1>/gi," ").replace(/<[^>]*>/g," ")).replace(/\s+/g," ").trim().slice(0,10000);
}
function safeUrl(s){try{const u=new URL(s);return u.protocol==="https:"&&!u.username&&!u.password?u.href:""}catch{return ""}}
async function boundedResponse(response){
 if(!response.ok)throw Error("HTTP "+response.status);const reader=response.body.getReader(),decoder=new TextDecoder();let count=0,parts=[];
 try{for(;;){const {done,value}=await reader.read();if(done)break;count+=value.byteLength;if(count>MAX_BYTES)throw Error("Response exceeds safe size limit");parts.push(decoder.decode(value,{stream:true}))}parts.push(decoder.decode());return JSON.parse(parts.join(""))}finally{await reader.cancel().catch(()=>{})}
}
export async function readBoard(board,fetcher=fetch){
 const endpoint=board.provider==="greenhouse"?"https://boards-api.greenhouse.io/v1/boards/"+board.slug+"/jobs?content=true":"https://api.lever.co/v0/postings/"+board.slug+"?mode=json";
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),15000);
 try{
  const data=await boundedResponse(await fetcher(endpoint,{method:"GET",headers:{"Accept":"application/json"},redirect:"error",signal:controller.signal}));
  const items=board.provider==="greenhouse"?data.jobs:data;if(!Array.isArray(items))throw Error("Invalid feed response");
  const location=x=>String(board.provider==="greenhouse"?x?.location?.name:x?.categories?.location||"");
  const rank=x=>/Australia|Philippines|Manila|Brisbane|Sydney|Perth|Melbourne|Remote|APAC/i.test(location(x))?0:1;
  const sorted=items.slice().sort((a,b)=>rank(a)-rank(b));const jobs=[];let invalid=0;
  for(const x of sorted.slice(0,MAX_JOBS)){
    const greenhouse=board.provider==="greenhouse",title=String((greenhouse?x?.title:x?.text)||"").trim().slice(0,180),url=safeUrl(greenhouse?x?.absolute_url:x?.hostedUrl);
    if(!title||!url){invalid++;continue}
    const description=htmlText(greenhouse?x.content:(x.descriptionPlain||x.description||"")+" "+(Array.isArray(x.lists)?x.lists.map(y=>y.content||"").join(" "):""));
    jobs.push({title,company:board.company,location:location(x).slice(0,180)||"Not stated",url,description,source:"live",skill_basis:"detected keywords; not verified requirements",deadline:"",updated:greenhouse&&typeof x.updated_at==="string"?x.updated_at.slice(0,40):"",checked:new Date().toISOString()})
  }
  return {source:board.slug,company:board.company,status:"ok",received:items.length,processed:jobs.length,truncated:Math.max(0,items.length-MAX_JOBS),invalid,jobs}
 }catch(e){return {source:board.slug,company:board.company,status:"failed",error:e.name==="AbortError"?"Feed timed out":"Feed unavailable or returned invalid data",jobs:[]}}finally{clearTimeout(timer)}
}
export async function handler(request,fetcher=fetch){
 const url=new URL(request.url);if(request.method!=="GET")return json({error:"Read-only endpoint"},405);
 if(url.pathname==="/api/jobs"){
  const ids=(url.searchParams.get("boards")||"").split(",").filter(Boolean);
  if(!ids.length||ids.length>6||new Set(ids).size!==ids.length||ids.some(id=>!SOURCE_CATALOG.boards.some(b=>b.slug===id)))return json({error:"Choose one to six configured employer boards"},400);
  const checked=new Date().toISOString(),sources=await Promise.all(ids.map(id=>readBoard(SOURCE_CATALOG.boards.find(b=>b.slug===id),fetcher)));
  return json({checked,sources:sources.map(({jobs,...s})=>s),jobs:sources.flatMap(s=>s.jobs)},sources.some(s=>s.status==="ok")?200:503)
 }
 const file=url.pathname==="/"?"index.html":url.pathname.slice(1);
 if(!Object.prototype.hasOwnProperty.call(ASSETS,file))return new Response("Not found",{status:404,headers});
 const kind=file.endsWith(".html")?"text/html; charset=utf-8":file.endsWith(".css")?"text/css; charset=utf-8":"application/javascript; charset=utf-8";
 return new Response(ASSETS[file],{headers:{...headers,"Content-Type":kind}})
}
export default {fetch:request=>handler(request)};
