const SOURCE='https://raw.githubusercontent.com/Hamim-Susmit/nyc-taxi-pipeline/taxi-published/snapshot.json';
const names=['data.json','daily.csv','zones.csv','sources.csv'];
const interval=3600000;
function valid(batch){
 if(!batch || !Number.isSafeInteger(batch.run) || typeof batch.files!=='object')return false;
 const files=batch.files;
 if(names.some(k=>typeof files[k]!=='string'||files[k].length>650000))return false;
 const data=JSON.parse(files['data.json'], (k,v)=>{
  if(/[<>"\\]/.test(k) || (typeof v==='string' && /[<>"\\]/.test(v)))throw Error('Unsafe content');
  return v;
 });
 return data.daily.length===366&&Object.keys(data.areas).length===263&&
 data.daily.reduce((s,d)=>s+d.trips,0)===39712988&&data.stats.trips===39712988&&
 names.slice(1).every(k=>!/(^|,)\s*[=+@]/m.test(files[k]));
}
async function update(db,prev){
 const now=Date.now();
 let batch=null;
 try{
  const res=await fetch(SOURCE,{redirect:'manual',headers:{'User-Agent':'NYCTaxiDashboard/1.0'}});
  if(!res.ok)console.warn('Release status '+res.status);
  if(res.ok){
   const x=await res.json();
   if(valid(x)&&x.run>=prev.run)batch=x;
  }
 }catch(e){console.warn('Snapshot source unavailable',String(e).slice(0,180));}
 if(batch)await db.prepare('UPDATE releases SET payload=?, run=?, checked=?, synced=? WHERE id=1 AND run<=?').bind(JSON.stringify(batch.files),batch.run,now,now,batch.run).run();
 else await db.prepare('UPDATE releases SET checked=? WHERE id=1').bind(now).run();
}
async function read(db,path){
 let row=await db.prepare('SELECT run,checked,synced FROM releases WHERE id=1').first();
 if(!row){
  if(!valid(seed))throw Error('Invalid baseline');
  await db.prepare('INSERT OR IGNORE INTO releases(id,run,payload,checked,synced) VALUES(1,?,?,0,0)').bind(seed.run,JSON.stringify(seed.files)).run();
  row={run:seed.run,checked:0,synced:0};
 }
 if(Date.now()-row.checked>interval || (path==='health.json' && !row.synced && Date.now()-row.checked>60000)){
  await update(db,row);
 }
 const current=await db.prepare('SELECT run,checked,synced,payload FROM releases WHERE id=1').first();
 if(path==='health.json')return JSON.stringify({status:'ok',store:'D1',run:current.run,checked:current.checked,synced:current.synced,year:2024});
 return JSON.parse(current.payload)[path];
}
export default {async fetch(request,env){
 const path=new URL(request.url).pathname.slice(1)||'index.html';
 if(!['GET','HEAD'].includes(request.method))return new Response('Read only',{status:405});
 if(![...names,'index.html','health.json'].includes(path))return new Response('Not found',{status:404});
 const html=path==='index.html',csv=path.endsWith('.csv');
 const headers={'content-type':(html?'text/html':csv?'text/csv':'application/json')+'; charset=utf-8',
 'cache-control':'no-store','x-content-type-options':'nosniff','referrer-policy':'no-referrer',
 'content-security-policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"};
 if(csv)headers['content-disposition']='attachment; filename="'+path+'"';
 try{
  const body=html?home:await read(env.DB,path);
  return new Response(request.method==='HEAD'?null:body,{headers});
 }catch(e){
  console.error('Failed to read reporting database',e.message);
  if(names.includes(path))return new Response(seed.files[path],{headers:{...headers,'x-snapshot':'fallback'}});
  return new Response('Reporting unavailable',{status:503});
 }
}};
