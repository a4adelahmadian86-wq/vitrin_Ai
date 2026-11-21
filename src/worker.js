const json=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{"content-type":"application/json; charset=utf-8","cache-control":"no-store","x-content-type-options":"nosniff","referrer-policy":"no-referrer"}});
const now=()=>new Date().toISOString();
const id=()=>crypto.randomUUID();
async function sha256Hex(value){const bytes=new TextEncoder().encode(value);const hash=await crypto.subtle.digest("SHA-256",bytes);return [...new Uint8Array(hash)].map(x=>x.toString(16).padStart(2,"0")).join("");}
function decodePart(part){const s=part.replace(/-/g,"+").replace(/_/g,"/");return Uint8Array.from(atob(s.padEnd(Math.ceil(s.length/4)*4,"=")),c=>c.charCodeAt(0));}
async function accessAuthorized(request,env){
 try{
  const token=request.headers.get("CF-Access-Jwt-Assertion");
  if(!token||!env.CF_ACCESS_TEAM_DOMAIN||!env.CF_ACCESS_AUD)return false;
  const [head,payload,signature]=token.split(".");
  if(!head||!payload||!signature)return false;
  const h=JSON.parse(new TextDecoder().decode(decodePart(head)));
  const p=JSON.parse(new TextDecoder().decode(decodePart(payload)));
  const domain=String(env.CF_ACCESS_TEAM_DOMAIN).replace(/^https?:\/\//,"").replace(/\/$/,"");
  const issuer="https://"+domain;
  if(p.iss!==issuer||!(Array.isArray(p.aud)?p.aud.includes(env.CF_ACCESS_AUD):p.aud===env.CF_ACCESS_AUD))return false;
  const seconds=Math.floor(Date.now()/1000);
  if(typeof p.exp!=="number"||p.exp<=seconds||(typeof p.nbf==="number"&&p.nbf>seconds))return false;
  const response=await fetch(issuer+"/cdn-cgi/access/certs",{cf:{cacheTtl:300}});
  if(!response.ok)return false;
  const keys=(await response.json()).keys||[];
  const jwk=keys.find(k=>k.kid===h.kid&&k.kty==="RSA");
  if(!jwk||h.alg!=="RS256")return false;
  const key=await crypto.subtle.importKey("jwk",jwk,{name:"RSASSA-PKCS1-v1_5",hash:"SHA-256"},false,["verify"]);
  return await crypto.subtle.verify("RSASSA-PKCS1-v1_5",key,decodePart(signature),new TextEncoder().encode(head+"."+payload));
 }catch{return false;}
}
async function dbHealth(env){try{await env.DB.prepare("SELECT 1 AS ok").first();return true;}catch{return false;}}
export default {
 async fetch(request,env,ctx){
  const url=new URL(request.url);
  if(url.pathname.startsWith("/api/")){
   if(!(await accessAuthorized(request,env)))return json({error:"برای استفاده از ویترین باید از درگاه ورود امن مالک عبور کنید."},401);
   if(request.method!=="GET"&&request.headers.get("Origin")!==url.origin)return json({error:"درخواست از مبدأ مجاز پذیرفته نشد."},403);
   if(request.method==="GET"&&url.pathname==="/api/health"){
    const database=await dbHealth(env);
    return json({status:database?"ok":"degraded",database,ai:!!env.AI,external_sending:false,mode:"foundation"});
   }
   if(request.method==="GET"&&url.pathname==="/api/dashboard"){
    try{
     const [tasks,content,leads,approvals,recent]=await Promise.all([
      env.DB.prepare("SELECT COUNT(*) AS n FROM tasks WHERE status IN ('queued','running','blocked')").first(),
      env.DB.prepare("SELECT COUNT(*) AS n FROM content_items WHERE status IN ('draft','qa','ready')").first(),
      env.DB.prepare("SELECT COUNT(*) AS n FROM leads WHERE status NOT IN ('won','lost')").first(),
      env.DB.prepare("SELECT COUNT(*) AS n FROM approval_requests WHERE status='pending'").first(),
      env.DB.prepare("SELECT id,title,status,created_at FROM tasks ORDER BY created_at DESC LIMIT 5").all()
     ]);
     return json({active_tasks:tasks.n,pending_content:content.n,open_leads:leads.n,pending_approvals:approvals.n,recent_tasks:recent.results||[]});
    }catch{return json({error:"پایگاه داده هنوز آماده نیست."},503);}
   }
   if(request.method==="GET"&&url.pathname==="/api/workflow"){
    try{const r=await env.DB.prepare("SELECT stage_id,stage_order,title,description,depends_on_json,acceptance_gate,status,updated_at FROM business_stages ORDER BY stage_order").all();return json({stages:r.results||[]});}catch{return json({stages:[],error:"مراحل گردش‌کار هنوز در پایگاه داده ثبت نشده‌اند."},503);}
   }
   if(request.method==="POST"&&url.pathname==="/api/tasks"){
    let body;try{body=await request.json();}catch{return json({error:"درخواست نامعتبر است."},400);}
    const title=String(body.title||"").trim();
    const description=String(body.description||"").trim();
    if(!title||title.length>180||description.length>4000)return json({error:"عنوان خالی یا بیش از حد طولانی است."},400);
    const stamp=now();const taskId=id();
    try{
     await env.DB.prepare("INSERT INTO tasks(id,title,description,status,priority,created_at,updated_at) VALUES(?,?,?,'queued',3,?,?)").bind(taskId,title,description,stamp,stamp).run();
     await env.DB.prepare("INSERT INTO audit_events(id,event_type,entity_id,details_json,created_at) VALUES(?,?,?,?,?)").bind(id(),"task.created",taskId,JSON.stringify({source:"owner_ui"}),stamp).run();
     return json({task:{id:taskId,title,description,status:"queued",created_at:stamp}},201);
    }catch{return json({error:"ثبت کار در پایگاه داده انجام نشد."},503);}
   }
   if(request.method==="GET"&&url.pathname==="/api/tasks"){
    try{const r=await env.DB.prepare("SELECT id,title,description,status,priority,created_at,updated_at FROM tasks ORDER BY created_at DESC LIMIT 100").all();return json({tasks:r.results||[]});}catch{return json({tasks:[]});}
   }
   if(request.method==="GET"&&url.pathname==="/api/approvals"){
    try{const r=await env.DB.prepare("SELECT id,action_type,destination,message_preview,message_text,attachments_json,payload_hash,status,created_at FROM approval_requests WHERE status='pending' ORDER BY created_at ASC").all();return json({approvals:r.results||[]});}catch{return json({approvals:[]});}
   }
   if(request.method==="POST"&&url.pathname==="/api/approvals"){
    let body;try{body=await request.json();}catch{return json({error:"درخواست نامعتبر است."},400);}
    const actionType=String(body.action_type||"message").slice(0,40);
    const destination=String(body.destination||"").trim();
    const messageText=String(body.message_text||"");
    const attachments=Array.isArray(body.attachments)?body.attachments.slice(0,20).map(a=>({name:String(a.name||"").slice(0,180),mime_type:String(a.mime_type||"application/octet-stream").slice(0,120),size:Number.isFinite(Number(a.size))?Math.max(0,Number(a.size)):0,sha256:String(a.sha256||"").slice(0,128)})):[];
    if(!destination||destination.length>300||!messageText.trim()||messageText.length>12000)return json({error:"مقصد یا متن پیام نامعتبر است."},400);
    const payload={action_type:actionType,destination,message_text:messageText,attachments};
    const payloadJson=JSON.stringify(payload);const payloadHash=await sha256Hex(payloadJson);const approvalId=id();const stamp=now();
    try{
     await env.DB.batch([
      env.DB.prepare("INSERT INTO approval_requests(id,action_type,destination,message_preview,payload_hash,status,created_at,message_text,attachments_json,payload_json) VALUES(?,?,?,?,?,'pending',?,?,?,?)").bind(approvalId,actionType,destination,messageText.slice(0,180),payloadHash,stamp,messageText,JSON.stringify(attachments),payloadJson),
      env.DB.prepare("INSERT INTO audit_events(id,event_type,entity_id,details_json,created_at) VALUES(?,?,?,?,?)").bind(id(),"approval.created",approvalId,JSON.stringify({payload_hash:payloadHash}),stamp)
     ]);
     return json({approval:{id:approvalId,destination,message_text:messageText,attachments,payload_hash:payloadHash,status:"pending"}},201);
    }catch{return json({error:"ثبت درخواست تأیید انجام نشد."},503);}
   }
   const decisionMatch=url.pathname.match(/^\/api\/approvals\/([0-9a-f-]+)\/decision$/i);
   if(request.method==="POST"&&decisionMatch){
    let body;try{body=await request.json();}catch{return json({error:"درخواست نامعتبر است."},400);}
    const approvalId=decisionMatch[1];const decision=String(body.decision||"");
    let record;try{record=await env.DB.prepare("SELECT * FROM approval_requests WHERE id=?").bind(approvalId).first();}catch{return json({error:"خواندن درخواست تأیید ناموفق بود."},503);}
    if(!record||record.status!=="pending")return json({error:"این درخواست دیگر در وضعیت انتظار نیست."},409);
    const currentHash=await sha256Hex(record.payload_json||"");
    if(currentHash!==record.payload_hash)return json({error:"محتوای درخواست پس از ثبت تغییر کرده است؛ تأیید مسدود شد."},409);
    const stamp=now();
    if(decision==="approve"){
     const results=await env.DB.batch([
      env.DB.prepare("UPDATE approval_requests SET status='approved',approved_hash=payload_hash,decided_at=? WHERE id=? AND status='pending'").bind(stamp,approvalId),
      env.DB.prepare("INSERT INTO audit_events(id,event_type,entity_id,details_json,created_at) VALUES(?,?,?,?,?)").bind(id(),"approval.approved",approvalId,JSON.stringify({payload_hash:currentHash}),stamp)
     ]);
     if(!results[0]?.meta?.changes)return json({error:"درخواست هم‌زمان تغییر کرده است؛ دوباره بررسی کنید."},409);
     return json({status:"approved",sent:false,message:"درخواست تأیید شد؛ این نسخه هنوز ارسال نشده است."});
    }
    if(decision==="reject"){
     const results=await env.DB.batch([
      env.DB.prepare("UPDATE approval_requests SET status='rejected',decided_at=? WHERE id=? AND status='pending'").bind(stamp,approvalId),
      env.DB.prepare("INSERT INTO audit_events(id,event_type,entity_id,details_json,created_at) VALUES(?,?,?,?,?)").bind(id(),"approval.rejected",approvalId,JSON.stringify({payload_hash:currentHash}),stamp)
     ]);
     if(!results[0]?.meta?.changes)return json({error:"درخواست هم‌زمان تغییر کرده است؛ دوباره بررسی کنید."},409);
     return json({status:"rejected"});
    }
    if(decision==="edit"){
     const messageText=String(body.message_text||"");
     if(!messageText.trim()||messageText.length>12000)return json({error:"متن اصلاح‌شده نامعتبر است."},400);
     const oldPayload=JSON.parse(record.payload_json);
     const payload={...oldPayload,message_text:messageText};
     const payloadJson=JSON.stringify(payload);const payloadHash=await sha256Hex(payloadJson);const newId=id();
     const results=await env.DB.batch([
      env.DB.prepare("UPDATE approval_requests SET status='cancelled',decided_at=? WHERE id=? AND status='pending'").bind(stamp,approvalId),
      env.DB.prepare("INSERT INTO approval_requests(id,action_type,destination,message_preview,payload_hash,status,created_at,message_text,attachments_json,payload_json) VALUES(?,?,?,?,?,'pending',?,?,?,?)").bind(newId,record.action_type,record.destination,messageText.slice(0,180),payloadHash,stamp,messageText,record.attachments_json||"[]",payloadJson),
      env.DB.prepare("INSERT INTO audit_events(id,event_type,entity_id,details_json,created_at) VALUES(?,?,?,?,?)").bind(id(),"approval.edited_replaced",approvalId,JSON.stringify({new_approval_id:newId,old_hash:currentHash,new_hash:payloadHash}),stamp)
     ]);
     if(!results[0]?.meta?.changes)return json({error:"درخواست هم‌زمان تغییر کرده است؛ دوباره بررسی کنید."},409);
     return json({status:"replaced",new_approval_id:newId,message:"نسخه قبلی لغو شد و نسخه اصلاح‌شده برای تأیید دوباره ثبت شد."},201);
    }
    return json({error:"تصمیم نامعتبر است."},400);
   }
   if(request.method==="POST"&&url.pathname==="/api/assistant"){
    let body;try{body=await request.json();}catch{return json({error:"درخواست نامعتبر است."},400);}
    const message=String(body.message||"").trim();if(!message||message.length>6000)return json({error:"متن درخواست خالی یا بیش از حد طولانی است."},400);
    if(!env.AI)return json({error:"موتور هوش مصنوعی هنوز به این نسخه متصل نشده است. پس از تکمیل اتصال، گفت‌وگو از همین بخش فعال می‌شود."},503);
    try{
     const result=await env.AI.run(env.AI_MODEL||"@cf/meta/llama-3.1-8b-instruct-fast",{messages:[
      {role:"system",content:"تو دستیار داخلی کسب‌وکار ویترین هستی. فارسی و روشن پاسخ بده. هدف، ساخت کسب‌وکار مستقل و درآمدزای هوش مصنوعی بر پایه کانال ویترین است. هیچ پیام بیرونی، انتشار، تعهد، خرید یا پرداختی انجام نده و ادعا نکن ابزار یا اتصال زنده داری. اگر درخواست نیازمند اقدام بیرونی است، فقط پیش‌نویس و مراحل لازم را توضیح بده. اطلاعات مشتری حساس را درخواست نکن."},
      {role:"user",content:message}
     ]});
     const reply=result?.response||result?.choices?.[0]?.message?.content||"پاسخی از مدل دریافت نشد.";
     const stamp=now();
     await env.DB.prepare("INSERT INTO chat_messages(id,role,content,created_at) VALUES(?,?,?,?)").bind(id(),"owner",message,stamp).run();
     await env.DB.prepare("INSERT INTO chat_messages(id,role,content,created_at) VALUES(?,?,?,?)").bind(id(),"assistant",reply,now()).run();
     return json({reply});
    }catch{return json({error:"ارتباط با موتور هوش مصنوعی برقرار نشد. هیچ عملیات بیرونی انجام نشده است."},502);}
   }
   return json({error:"مسیر API پیدا نشد."},404);
  }
  const asset=await env.ASSETS.fetch(request);
  const headers=new Headers(asset.headers);
  headers.set("x-content-type-options","nosniff");
  headers.set("referrer-policy","no-referrer");
  headers.set("permissions-policy","camera=(), microphone=(), geolocation=()");
  headers.set("content-security-policy","default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'");
  return new Response(asset.body,{status:asset.status,statusText:asset.statusText,headers});
 }
};
