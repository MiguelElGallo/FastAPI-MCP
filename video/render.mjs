/** Editable 1080p tutorial. Run from video/ with Node, npm ci and FFmpeg. */
import fs from 'node:fs';
import { once } from 'node:events';
import { spawn, execFileSync } from 'node:child_process';
import { createCanvas, loadImage } from '@napi-rs/canvas';

const W=1920,H=1080,FPS=30;
const out='../docs/assets/demo';
const dir=process.env.TMPDIR;
if (!dir) throw Error('Choose a scratch directory with TMPDIR');
const times=JSON.parse(fs.readFileSync('source/timings.json'));
const cuts=[
 ['extras',0,10.5],['narration',0,25.5],['extras',10.5,50.5],
 ['narration',25.5,55.5],['extras',50.5,62],['narration',55.5,91]
];
let total=0;
const cues=[];
const timecode=t=>new Date(Math.round(t*1000)).toISOString().slice(11,23);
for(const [file,a,b] of cuts){
 for(const row of times[file].filter(r=>r.start>=a && r.start<b)){
   const text=row.text.replaceAll('A Z D up','azd up').replaceAll('Fast A P I','FastAPI')
   .replaceAll('M C P','MCP').replaceAll('A P I','API').replaceAll('P K C E','PKCE')
   .replaceAll('I D','ID').replaceAll('four oh one','401');
   cues.push(timecode(row.start+total-a)+' --> '+timecode(row.end+total-a)+'\n'+text);
 }
 total+=b-a;
}
fs.writeFileSync(out+'.vtt','WEBVTT\n\n'+cues.join('\n\n')+'\n');
const frames=createCanvas(W,H), c=frames.getContext('2d');
const img={};
for(const name of ['planner','reader','loopback','redirect','region','sku','free','swagger','session']){
 img[name]=await loadImage('source/'+name+'.jpg');
}
for(const name of ['expose.png','list.jpg','planner-perms.jpg','reader-perms.jpg']){
 img[name.split('.')[0]]=await loadImage('../docs/assets/entra/'+name);
}
const read=name=>fs.readFileSync('source/'+name+'.txt','utf8').trim().split('\n');
const reader=read('reader'),planner=read('planner'),deploy=read('deploy');
const bg='#081F2D',panel='#103345',ink='#F6FBFA',mint='#61E7C4',sky='#83C9FF',dim='#ADCAD7',gold='#FFCA79';
const ease=t=>1-(1-Math.max(0,Math.min(1,t)))**3;
let sec,age,index;
const starts=[0,10.5,18,27,36,46,56,66,76,86,96,106,117.5,127.5,136.5,144.5];
const names=['Overview','The question','Environment','Identity setup','App registrations','Expose an API','API permissions','Redirect URI','Deployment','Discovery','Browser sign-in','Verification','Token claims','Reader','Planner','Automation'];
function rect(x,y,w,h,r,color,outline=false){
 c.beginPath(); c.roundRect(x,y,w,h,r);
 if(outline){c.strokeStyle=color;c.lineWidth=outline===true?2:outline;c.stroke()}
 else {c.fillStyle=color;c.fill()}
}
function txt(str,x,y,size,color=ink,weight=500,align='left',mono=false,max=1800){
 c.font=weight+' '+size+'px '+(mono?'"Menlo",monospace':'"Avenir Next","Arial",sans-serif');
 c.fillStyle=color;c.textAlign=align;c.textBaseline='middle';
 c.fillText(str,x,y,max);
}
function mono(str,x,y,size,color=dim,max=1660){txt(str,x,y,size,color,500,'left',true,max)}
function center(str,x,y,size,color=ink,weight=600){txt(str,x,y,size,color,weight,'center')}
function appear(t,cb,d=.46){
 const p=ease((age-t)/d); if(p<=0)return;
 c.save();c.globalAlpha*=p;c.translate(0,18*(1-p));cb();c.restore();
}
function shot(name,x,y,width,corner=12){
 const im=img[name],height=width/im.width*im.height;
 c.save();c.beginPath();c.roundRect(x,y,width,height,corner);c.clip();c.drawImage(im,x,y,width,height);c.restore();
}
function mark(x,y,s){
 c.save();c.translate(x,y);c.scale(s,s);rect(0,0,60,60,14,'#007a72');
 for(const k of [14,26,38]){
   c.save();c.translate(k,14);if(k===38)c.rotate(-.23);
   rect(0,0,9,32,1,k===38?'#a1e4ff':ink);
   rect(1,7,7,3,1,'#0b6966');c.restore();
 }
 c.restore();
}
function canvas(){
 rect(0,0,W,H,0,bg);
 const g=c.createLinearGradient(0,0,W,0);g.addColorStop(0,'#0b3440');g.addColorStop(1,'#0a2643');
 rect(0,0,W,121,0,g);
 mark(85,31,1); txt('Stockroom',167,63,38,ink,650);
 mono('FASTAPI   /   MCP   /   ENTRA ID',460,65,21,dim);
 txt(names[index],1748,62,29,dim,500,'right');mono(String(index+1).padStart(2,'0'),1780,63,26,mint);
 rect(0,1073,1920,7,0,panel);rect(0,1073,1920*sec/total,7,0,mint);
}
function heading(t,sub=''){
 txt(t,90,201,57,ink,600,'left',false,1730);
 if(sub)txt(sub,94,276,31,dim);
}
function terminal(x,y,w,h,label='TERMINAL'){
 rect(x,y,w,h,26,'#061522');rect(x,y,w,h,26,'#29526a',2);
 for(let i=0;i<3;i++){rect(x+33+i*25,y+27,13,13,7,[mint,sky,'#50748c'][i])}
 mono(label,x+130,y+36,20,dim);rect(x,y+68,w,2,0,'#224355');
}
function command(str,x,y,start=0,size=34,width=1580,dur=1.5){
 const u=Math.max(0,Math.min(1,(age-start)/dur));
 if(!u)return;
 mono('$',x,y,size,mint);mono(str.slice(0,Math.ceil(str.length*u)),x+44,y,size,ink,width);
}
function line(x1,y,x2,color,progress=1){
 const end=x1+(x2-x1)*progress,sign=x1<x2?1:-1;
 c.strokeStyle=color;c.lineWidth=5;c.beginPath();c.moveTo(x1,y);c.lineTo(end,y);c.stroke();
 if(progress>.2){c.beginPath();c.moveTo(end-14*sign,y-11);c.lineTo(end,y);c.lineTo(end-14*sign,y+11);c.stroke()}
}
function shelf(x,y,n,propose,t,s=1){
 c.save();c.translate(x,y);c.scale(s,s);
 for(let i=0;i<20;i++){
  const j=i%10,k=Math.floor(i/10),xx=j*70,yy=k*188;
  rect(xx,yy,55,156,6,'#396071',2);
  if(i>=n&&!propose)continue;
  const a=ease((t-(i<n?i*.055:((i-n)*.12+1.5)))/.44);
  if(a<=0)continue;
  const color=i<n?mint:sky;
  c.save();c.translate(xx,yy-40*(1-a));c.globalAlpha*=a;
  rect(0,0,55,156,6,color);rect(8,0,3,156,0,'#0c625f');rect(17,24,30,8,2,bg);
  rect(17,38,26,3,1,bg);rect(20,129,20,6,2,bg);c.restore();
 }
 for(let i=0;i<2;i++)rect(-17,159+188*i,723,8,2,'#7596a4');
 c.restore();
}
function piece(x,y,w,n,t,c0){
 rect(x,y,w,124,18,panel);rect(x,y,7,124,4,c0);
 mono(n,x+31,y+38,23,c0);txt(t,x+32,y+85,32,ink,550,'left',false,w-52);
}
function outline(x,y,w,h){rect(x,y,w,h,10,'#006cde',5)}
function stage(){
 switch(index){
 case 0:{
  mono('AZURE   /   HANDS-ON TUTORIAL',99,235,26,mint);
  txt('FastAPI + MCP',89,360,107,ink,650);
  txt('with Microsoft Entra ID',92,478,66,sky,550);
  txt('One deployment. One token per client.',96,609,39,dim);
  const x=1055;
  appear(.15,()=>piece(x,209,740,'01   AZURE DEVELOPER CLI','Deploy the Python application',sky));
  appear(3.9,()=>piece(x,407,740,'02   REST + MCP','Ask both interfaces for inventory',mint));
  appear(7.5,()=>piece(x,605,740,'03   MICROSOFT ENTRA ID','Verify the token and its permissions',sky));
  appear(1,()=>{rect(97,763,737,6,3,'#255667');rect(97,763,737*ease((age-1)/8),6,3,mint)});
  break;
 }
 case 1:
  heading('How many notebooks do we need?','NB-01    /    Field notebook');
  shelf(150,428,14,false,age,1.12);
  txt('14',1070,501,184,mint,600);txt('in stock',1327,531,54);
  appear(2.4,()=>{txt('20',1070,696,130,sky,600);txt('needed for the workshop',1270,712,39)});
  break;
 case 2:
  heading('Choose a subscription and region','Start in the cloned repository. Set SUB to your subscription ID.');
  terminal(90,344,1740,443,'SETUP    /    PYTHON 3.12');
  command('uv sync --frozen',141,480,.05,36,1600,.7);
  command('az login',141,553,.84,36,1600,.55);
  command('azd auth login',141,626,1.53,36,1600,.64);
  command('azd env new stockroom27 --subscription "$SUB" --location swedencentral',141,699,2.4,35,1550,2.25);
  appear(4.85,()=>txt('Check Linux F1 availability and any separately billed services first.',99,865,36,mint));
  break;
 case 3:
  heading('Create the identities','Run the setup once for this environment. It uses your Azure CLI session.');
  terminal(90,338,1740,250,'TERMINAL    /    MICROSOFT GRAPH');
  command('uv run python scripts/identity.py setup --subscription "$SUB"',145,475,.05,37,1580,1.95);
  for(const [j,label] of ['API','Reader','Planner'].entries()){
   appear(2.1+j*.82,()=>piece(90+j*590,696,550,['RESOURCE','PUBLIC CLIENT','PUBLIC CLIENT'][j],label,j?mint:sky));
  }
  appear(6.6,()=>txt('No client secrets',94,906,34,mint));break;
 case 4:
  heading('Find the three registrations','Azure portal     /     Microsoft Entra ID     /     App registrations');
  shot('list',92,342,953);
  appear(.6,()=>piece(1125,345,690,'01   ALL APPLICATIONS','Include apps created via Graph',sky));
  appear(3,()=>piece(1125,536,690,'02   SEARCH','Filter by Stockroom',mint));
  appear(5.1,()=>{piece(1125,727,690,'03   OPEN THE API','Select the row ending in api',sky);outline(144,674,463,69)});
  break;
 case 5:
  heading('Expose an API');
  shot('expose',90,269,1740);
  if(age<3)outline(93,832,343,49);
  if(age>=3){outline(1141,789+(age>=7.32?43:0),441,44);
   mono(age<7.32?'Inventory.Read   /   Look up stock':'Inventory.Plan   /   Preview the shortfall',95,966,31,mint)}
  break;
 case 6:{
  const r=age>=5.4;
  heading(r?'Reader requests one permission':'Planner requests both permissions');
  if(age<3.12){shot('planner',133,252,1654);outline(141,748,306,45)}
  else {
   mono('PLANNER    /    API permissions',95,302,26,mint);
   shot('planner-perms',94,346,1620);
   if(r){mono('READER    /    API permissions',95,673,26,sky);shot('reader-perms',94,709,1620)}
  }break;
 }
 case 7:
  heading('Check the desktop redirect');
  if(age<4.2){shot('redirect',122,249,1676);outline(126,628,325,45);outline(1028,893,174,48)}
  else {shot('loopback',96,312,1690);
   piece(96,724,522,'BROWSER','Authorization code',sky);
   line(618,786,1260,mint,ease((age-4.2)/2.5));mono('http://localhost',766,742,31,mint);
   piece(1260,724,557,'PYTHON','MSAL loopback listener',mint)}
  break;
 case 8:
  heading('Deploy with azd up','Azure App Service     /     Sweden Central     /     Actual run, condensed');
  terminal(87,339,1104,576,'AZD    /    LOG EXCERPTS');
  command('azd up',127,470,0,40,890,.68);
  deploy.slice(1,8).forEach((row,i)=>appear(1.05+i*.63,()=>mono(row,129,548+i*48,27,i>1?mint:dim,1010)));
  appear(2.24,()=>{shot('sku',1250,345,555);shot('region',1250,631,555)});
  appear(5.74,()=>txt('Deployed in 2 minutes 38 seconds',1256,883,30,mint));break;
 case 9:
  heading('Start the Reader client','The client checks the challenge before opening the browser.');
  terminal(90,333,1740,373,'READER    /    CLIENT OUTPUT');
  command('uv run python -m client --profile reader',138,467,0,37);
  reader.slice(0,3).forEach((row,i)=>appear(1.8+i*1.55,()=>mono(row,138,542+i*57,32,i===1?gold:ink)));
  appear(5.54,()=>{mono('GET  /.well-known/oauth-protected-resource/mcp',106,803,34,mint);
   txt('Match the resource, tenant and scopes to local settings.',108,881,35,dim)});break;
 case 10:
  heading('Sign in with Microsoft Entra ID','The browser handles sign-in. MSAL keeps the access token in memory.');
  piece(98,348,490,'DESKTOP CLIENT','Python + MSAL',mint);
  piece(1323,348,490,'AUTHORIZATION SERVER','Microsoft Entra ID',sky);
  for(const [i,t] of ['Open browser with PKCE challenge','Return code to localhost','Exchange code + verifier','Receive access token'].entries()){
   const right=i%2===0,y=561+i*112;
   appear(.3+i*2.17,()=>{center(t,953,y-32,32,ink,500);line(right?345:1570,y,right?1570:345,right?sky:mint,ease((age-.3-i*2.17)/1.3))});
  }break;
 case 11:
  heading('What the API verifies','The same policy runs for REST routes and MCP tools.');
  if(age<3.3)shot('swagger',91,332,1738);
  else {
   shot('session',96,370,977);
   [['iss + tid','Expected issuer and tenant'],['aud','Stockroom API'],['azp','Registered desktop client'],['scp','Delegated permission']].forEach(([k,v],i)=>appear(3.3+i*.97,()=>piece(1142,305+i*155,669,k,v,i%2?mint:sky)));
   appear(4,()=>txt('✓   Signature and expiration',108,660,43,mint));
   appear(7.25,()=>txt('Return a masked summary only.',108,781,42,ink));
  }break;
 case 12:
  heading('Read the verified token claims','GET /api/session     /     Identifiers are displayed as aliases');
  terminal(90,330,1740,287,'READER    /    CLIENT OUTPUT');
  reader.slice(3,5).forEach((row,i)=>appear(.14+i*.68,()=>mono(row,140,461+i*78,36,i?mint:ink)));
  appear(1.9,()=>piece(90,698,543,'aud','Who is the token for?',sky));
  appear(4.8,()=>piece(682,698,543,'scp','What can it do?',mint));
  appear(7,()=>piece(1274,698,543,'expires in','Remaining lifetime',sky));
  break;
 case 13:
 case 14:{
  const p=index===14,log=p?planner:reader;
  heading(p?'Planner can preview the shortfall':'Reader can check stock only',p?'Same user, second sign-in. Compare the scopes returned by Entra.':'The planning tool is hidden. A direct call is denied too.');
  terminal(90,333,1740,418,p?'PLANNER    /    CLIENT OUTPUT':'READER    /    CLIENT OUTPUT');
  command('uv run python -m client --profile '+(p?'planner':'reader'),139,461,0,32,1560,.9);
  [p ? log[4] : log[5],log[6],log[8],log[9]].forEach((row,i)=>appear([.8,1.5,3.05,4.4][i],()=>mono(row,139,523+i*56,31,i===2&&!p?gold:mint)));
  appear(2.47,()=>{txt(p?'20  −  14  =  6':'14 notebooks',98,862,70,p?sky:mint,600);
   txt(p?'Preview only. No order was placed.':'REST and MCP agree.',746,862,45,ink)});
  break;
 }
 case 15:
  heading('Automate with GitHub Actions','Optional Azure release workflow');
  [['GitHub Actions','Approved job'],['Entra federation','Short-lived access'],['Azure Developer CLI','azd up']].forEach(([n,t],i)=>{
    appear(.24+i*.98,()=>piece(92+i*610,435,510,n,t,i===1?mint:sky));
    if(i<2)line(605+i*610,496,696+i*610,mint,ease((age-1.08-i*.95)/.6))
  });
  appear(2.35,()=>txt('This repository automates tests and Pages. Azure deployment stays manual.',96,666,36,dim));
  appear(4.35,()=>{txt('Follow the tutorial',95,808,42,ink);mono('miguelelgallo.github.io/FastAPI-MCP/',96,892,46,mint)});break;
 }
}
function draw(t){
 sec=t;index=starts.findLastIndex(s=>t>=s);age=t-starts[index];
 canvas();stage();
}
if(process.argv[2]==='--proof'){
 for(let i=0;i<starts.length;i++){
  draw(starts[i]+(i===0?8.8:Math.min(7.8,(starts[i+1]??total)-starts[i]-.7)));
  fs.writeFileSync(dir+'/proof-'+String(i).padStart(2,'0')+'.jpg',frames.toBuffer('image/jpeg',90));
 }
 process.exit();
}
draw(9);fs.writeFileSync(out+'.jpg',frames.toBuffer('image/jpeg',94));
const mix=dir+'/stockroom-audio.wav';
const filter=cuts.map(([f,a,b],i)=>'['+(f==='extras'?1:0)+':a]atrim=start='+a+':end='+b+',asetpts=PTS-STARTPTS[a'+i+']').join(';');
execFileSync('ffmpeg',['-v','error','-y','-i','source/narration.flac','-i','source/extras.flac','-filter_complex',
 filter+';'+cuts.map((_,i)=>'[a'+i+']').join('')+'concat=n=6:v=0:a=1,loudnorm=I=-16:TP=-1.5:LRA=8','-ar','48000',mix]);
const ff=spawn('ffmpeg',['-v','error','-y','-f','rawvideo','-pix_fmt','rgba','-s','1920x1080','-r',String(FPS),'-i','pipe:0','-i',mix,'-c:v','libx264','-threads','6','-preset','veryfast','-crf','17','-vf','scale=out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-b:a','160k','-movflags','+faststart',out+'.mp4'],{stdio:['pipe','inherit','inherit']});
for(let i=0;i<total*FPS;i++){
 if(i%300===0)console.log(i/FPS,'seconds');
 draw(i/FPS);
 if(!ff.stdin.write(frames.data()))await once(ff.stdin,'drain');
}
ff.stdin.end();const [status]=await once(ff,'close');process.exitCode=status;
