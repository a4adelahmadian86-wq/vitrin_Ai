const json=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{"content-type":"application/json; charset=utf-8","cache-control":"no-store"}});
const now=()=>new Date().toISOString();
const id=()=>crypto.randomUUID();
async function dbHealth(env){try{await env.DB.prepare("SELECT 1 AS ok").first();return true;}catch{return false;}}
export default {
 async fetch(request,env,ctx){
  const url=new URL(request.url);
  if(url.pathname.startsWith("/api/")){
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
   if(request.method==="GET"&&url.pathname==="/api/tasks"){
    try{const r=await env.DB.prepare("SELECT id,title,description,status,priority,created_at,updated_at FROM tasks ORDER BY created_at DESC LIMIT 100").all();return json({tasks:r.results||[]});}catch{return json({tasks:[]});}
   }
   if(request.method==="GET"&&url.pathname==="/api/approvals"){
    try{const r=await env.DB.prepare("SELECT id,action_type,destination,message_preview,status,created_at FROM approval_requests WHERE status='pending' ORDER BY created_at ASC").all();return json({approvals:r.results||[]});}catch{return json({approvals:[]});}
   }
   if(request.method==="POST"&&url.pathname==="/api/assistant"){
    let body;try{body=await request.json();}catch{return json({error:"درخواست نامعتبر است."},400);}
    const message=String(body.message||"").trim();if(!message||message.length>6000)return json({error:"متن درخواست خالی یا بیش از حد طولانی است."},400);
    if(!env.AI)return json({error:"موتور هوش مصنوعی هنوز به این نسخه متصل نشده است. پس از تکمیل اتصال، گفت‌وگو از همین بخش فعال می‌شود."},503);
    try{
     const result=await env.AI.run(env.AI_MODEL||"@cf/meta/llama-3.1-8b-instruct",{messages:[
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
  return env.ASSETS.fetch(request);
 }
};