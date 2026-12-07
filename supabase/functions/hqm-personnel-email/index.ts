const originHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
  'Access-Control-Allow-Headers': 'authorization, apikey, content-type, x-client-info',
  'Cache-Control': 'no-store',
};
const reply = (status: number, message: object) => Response.json(message, {status, headers: originHeaders});
Deno.serve(async request => {
  if (request.method === 'OPTIONS') return new Response(null, {headers: originHeaders});
  if (request.method !== 'POST') return reply(405, {error:'Metode tidak tersedia.'});
  const url = Deno.env.get('SUPABASE_URL')!;
  const service = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!;
  const auth = request.headers.get('authorization');
  if (!auth?.startsWith('Bearer ')) return reply(401,{error:'Sesi diperlukan.'});
  const headers = {apikey:service, Authorization:'Bearer '+service, 'Content-Type':'application/json'};
  const rpc = (name: string, body: object) => fetch(url+'/rest/v1/rpc/'+name, {method:'POST',headers,body:JSON.stringify(body)});
  try {
    const check = await fetch(url+'/auth/v1/user',{headers:{apikey:service, Authorization:auth}});
    if (!check.ok) return reply(check.status>=500?503:401,{error:'Sesi tidak dapat diverifikasi.'});
    const identity = await check.json();
    if (!identity.id || identity.is_anonymous) return reply(403,{error:'Akses ditolak.'});
    const body = await request.json().catch(()=>null);
    if (!body || !['read','save'].includes(body.action) || typeof body.personnel_id!=='string' ||
        !/^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(body.personnel_id)) return reply(400,{error:'Personel tidak valid.'});
    const email = body.action==='save' ? String(body.email??'').trim().toLowerCase() : null;
    const prepared = await rpc('hqm_prepare_email',{caller:identity.id,person:body.personnel_id,address:email});
    const op = await prepared.json();
    if(!prepared.ok){
      if(op.message==='forbidden')return reply(403,{error:'Hanya Administrator aktif yang dapat mengelola Email Auth.'});
      if(op.message==='duplicate_email')return reply(409,{error:'Email sudah digunakan akun lain.'});
      if(op.code==='23505')return reply(409,{error:'Perubahan akun ini sedang diproses.'});
      if(op.message==='invalid_email'||op.code==='P0002')return reply(400,{error:'Email atau personel tidak valid.'});
      return reply(503,{error:'Pemeriksaan akun gagal.'});
    }
    if(body.action==='read'||op.unchanged)return reply(200,op);
    const path='/auth/v1/admin/users'+(op.auth_id?'/'+encodeURIComponent(op.auth_id):'');
    const changed=await fetch(url+path,{method:op.auth_id?'PUT':'POST',headers,body:JSON.stringify({
      ...(op.auth_id ? {} : {id:op.id}),email,email_confirm:true,app_metadata:{hqm_email_operation:op.id}
    })});
    if(!changed.ok){
      const error=await changed.json().catch(()=>({}));
      await rpc('hqm_cancel_email',{operation:op.id,caller:identity.id});
      if(['email_exists','user_already_exists'].includes(error.code)||changed.status===409)
        return reply(409,{error:'Email sudah digunakan akun lain.'});
      return reply(changed.status>=500?503:400,{error:'Supabase Auth menolak perubahan email.'});
    }
    return reply(200,{ok:true});
  } catch {return reply(503,{error:'Layanan akun belum tersedia. Periksa kembali alamat sebelum mencoba ulang.'});}
});
