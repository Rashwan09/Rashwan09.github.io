const {chromium}=require('playwright'); const fs=require('fs'); const crypto=require('crypto'); const path=require('path');
const DASH=process.env.DASH_HTML||'/home/claude/repo3/team-dashboard-prov-a7f3k9.html';
const EMAILS=process.env.OUT_JSON||'/home/claude/emails_december.json';
const TGT_HTML=process.env.TGT_HTML||'/home/claude/targets_2027.html';
const OUTDIR=process.env.OUTDIR||'/home/claude/out';
const emails=JSON.parse(fs.readFileSync(EMAILS,'utf8'));
fs.mkdirSync(OUTDIR+'/reports',{recursive:true});
const sha=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
(async()=>{
  const b=await chromium.launch();
  const pg=await b.newPage({viewport:{width:900,height:1500},deviceScaleFactor:1});
  const errs=[];pg.on('pageerror',e=>errs.push(e.message));
  await pg.goto('file://'+path.resolve(DASH),{waitUntil:'load'});
  await pg.waitForTimeout(1800);
  const man={generated_at:new Date().toISOString(),targets:null,emails:[]};
  let ok=0,fail=[];
  for(const e of emails){
    const found=await pg.evaluate(n=>{try{window.openAgentReport(n);return !!document.querySelector('.arv2');}catch(x){return 'ERR:'+x.message;}},e.roster);
    await pg.waitForTimeout(650);
    const rp=OUTDIR+'/reports/'+e.report;
    await pg.pdf({path:rp,printBackground:true,format:'A4',margin:{top:'10mm',bottom:'10mm',left:'8mm',right:'8mm'}});
    if(found===true)ok++; else fail.push(e.roster+'('+found+')');
    man.emails.push({roster:e.roster,to:e.to,cc:e.cc,from:e.from,subject:e.subject,html:e.html,report:rp,report_sha:sha(rp)});
  }
  const tp=OUTDIR+'/Provident_2027_Targets_KPIs.pdf';
  const pg2=await b.newPage();
  await pg2.goto('file://'+path.resolve(TGT_HTML),{waitUntil:'networkidle'});
  await pg2.waitForTimeout(1000);
  await pg2.pdf({path:tp,printBackground:true,format:'A4'});
  man.targets={path:tp,sha:sha(tp)};
  await b.close();
  fs.writeFileSync(OUTDIR+'/manifest.json',JSON.stringify(man,null,1));
  console.log('RENDERED ok='+ok+'/'+emails.length+(fail.length?' FAIL:'+fail.join('|'):'')+(errs.length?' ERR:'+errs.slice(0,2).join('|'):''));
})();
