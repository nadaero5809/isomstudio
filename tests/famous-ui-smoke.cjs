const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),net=require('node:net'),crypto=require('node:crypto');
const {spawn,spawnSync}=require('node:child_process');
const {once}=require('node:events');
const rt=require('../tools/runtime.cjs').runtime();

async function test(mode,browser){
 const temp=fs.mkdtempSync(path.join(os.tmpdir(),'isom-famous-'));
 const platformCase=['platform','resume'].includes(mode);
 const colors=platformCase?['red','blue','green','yellow','magenta']:['red','blue','green','yellow'];
 const videos=colors.map((color,i)=>{
  const video=path.join(temp,'animal-'+i+'.mp4');
  const rotation=platformCase&&i===2;
  const dimensions=platformCase&&(i===1||rotation)?'240x160':'160x240';
  const length=platformCase?10:2.4;
  const args=['-v','error','-f','lavfi','-i','color=c='+color+':s='+dimensions+':r=30:d='+length];
  if(i<2)args.push('-f','lavfi','-i','sine=frequency=400:duration=2.4');
  args.push('-c:v','libx264','-threads','1',video);
  assert.equal(spawnSync(rt.ffmpeg,args).status,0);
  if(rotation){
   const rotated=path.join(temp,'rotated.mp4');
   const result=spawnSync(rt.ffmpeg,['-v','error','-display_rotation:v:0','90','-i',video,'-c','copy',rotated]);
   assert.equal(result.status,0,result.stderr?.toString());
   fs.renameSync(rotated,video);
  }
  return video;
 });
 const port=await new Promise(resolve=>{const server=net.createServer();server.listen(0,'127.0.0.1',()=>{const n=server.address().port;server.close(()=>resolve(n))});});
 const token=crypto.randomBytes(32).toString('hex'),base='http://127.0.0.1:'+port;
 const headers={Authorization:'Bearer '+token};
 const launch=(scenario)=>spawn(rt.python,['-B','-u',path.join(rt.root,'tests/seller_fixture_server.py')],{stdio:['ignore','ignore','inherit'],windowsHide:true,
   env:{...process.env,ISOM_FIXTURE_FAMOUS:scenario,ISOM_FIXTURE_BROWSER:'1',ISOM_DATA_DIR:temp,SIDECAR_TOKEN:token,
    SIDECAR_PORT:String(port),ISOM_FFMPEG:rt.ffmpeg,ISOM_FFPROBE:rt.ffprobe}});
 let server=launch(mode);
 const context=await browser.newContext();
 try{
  const page=await context.newPage();
  let live=false;
  for(let i=0;i<80;i++){
   try{if((await fetch(base+'/health',{headers})).ok){live=true;break;}}catch{}
   if(server.exitCode!==null)break;
   await new Promise(r=>setTimeout(r,100));
  }
  assert.ok(live,'sidecar did not start');
  await page.goto(base+'/#token='+token);
  if(mode==='complete'){
   await page.locator('.sidebar').getByRole('button',{name:/설정/}).click();
   await page.getByRole('button',{name:'모델 목록 조회'}).click();
   await page.getByText(/이 키로 조회한 Flash 모델 2개/).waitFor();
   const model=page.getByRole('combobox',{name:'Gemini 모델'});
   const gemini=page.locator('.keyrow').filter({has:page.getByLabel('Gemini 키 1',{exact:true})});
   const field=await gemini.getByLabel('Gemini 키 1',{exact:true}).boundingBox();
   const row=await gemini.boundingBox();
   assert.ok(field.width>row.width*.48, JSON.stringify({field,row,display:await gemini.evaluate(node=>getComputedStyle(node).display),columns:await gemini.evaluate(node=>getComputedStyle(node).gridTemplateColumns)}));
   await gemini.getByText('현재 사용 키',{exact:true}).waitFor();
   await gemini.getByRole('button',{name:'테스트',exact:true}).click();
   await gemini.getByRole('status').filter({hasText:'키 연결 확인 · Google 모델 목록 응답 성공'}).waitFor({timeout:7000});
   await page.getByRole('button',{name:'선택 키 생성 테스트'}).click();
   await gemini.getByRole('status').filter({hasText:'생성 테스트 성공 · gemini-3.8-flash'}).waitFor();
   await page.getByText(/최근 요청 · gemini-3.8-flash HTTP 200/).waitFor();
   const limited=page.getByRole('group',{name:'Gemini 키 2 설정'});
   await limited.getByLabel('Gemini 키 2',{exact:true}).fill('fixture-quota-key');
   await limited.getByRole('button',{name:'연결',exact:true}).click();
   await limited.getByText('현재 사용 키',{exact:true}).waitFor();
   await model.selectOption('gemini-3.5-flash-lite');
   await limited.getByRole('button',{name:'테스트',exact:true}).click();
   await limited.getByRole('status').filter({hasText:'키 연결 확인 · Google 모델 목록 응답 성공'}).waitFor({timeout:7000});
   await page.getByRole('button',{name:'선택 키 생성 테스트'}).click();
   await limited.getByRole('alert').filter({hasText:/Gemini HTTP 429/}).waitFor();
   await limited.getByText(/무료 일일 한도 도달 · .*초기화 기준/).waitFor();
   await limited.getByText('최근 요청',{exact:true}).waitFor();
   await page.getByRole('combobox',{name:'사용 키 슬롯'}).selectOption('1');
   await gemini.getByText('현재 사용 키',{exact:true}).waitFor();
   const youtube=page.locator('.panel').filter({has:page.getByText('YouTube Data API · 영상 검색',{exact:true})});
   const key=youtube.getByLabel('YouTube Data API 키',{exact:true});
   await key.fill('temporary-fixture-key');
   await youtube.getByRole('button',{name:'연결',exact:true}).click();
   await youtube.getByText(process.platform==='win32'?'PC에 저장됨':'키 등록됨',{exact:true}).waitFor();
   await youtube.getByRole('button',{name:'해제',exact:true}).click();
   await youtube.getByText('미연결',{exact:true}).waitFor();
   await key.fill('fixture-youtube-key');
   await youtube.getByRole('button',{name:'연결',exact:true}).click();
   await youtube.getByRole('button',{name:'테스트',exact:true}).click();
   await youtube.getByRole('status').filter({hasText:'YouTube Data API 검색 테스트 성공'}).waitFor();
   assert.equal(await key.inputValue(),'');
   const status=await(await fetch(base+'/api/collect/youtube/key',{headers})).json();
   assert.deepEqual(status.data,{configured:true,masked:'••••-key',source:process.platform==='win32'?'saved':'session'});
  }
  await page.locator('.sidebar').getByRole('button',{name:/바이럴 쇼츠 자동생성/}).click();
  const production=page.locator('.production-screen');
  const captionFilter=production.getByRole('checkbox',{name:'무자막영상',exact:true});
  assert.equal(await captionFilter.isChecked(),true);
  const languages=production.getByRole('group',{name:'영상 검색 언어'});
  if(mode==='languages'){
   const topicType=production.getByLabel('주제 유형');
   assert.deepEqual(await topicType.locator('option').allTextContents(),[
    '음식·먹거리 랭킹','K-팝·아이돌·음악 랭킹','쇼핑·꿀템 랭킹','게임·애니·캐릭터 티어리스트','스포츠 랭킹',
    '동물·귀여움 랭킹','여행·장소 랭킹','지식·충격 사실 랭킹','뷰티·패션·라이프스타일 랭킹','밈·웃음·만족 영상 랭킹','바이럴 스타일',
   ]);
   assert.equal(await topicType.inputValue(),'animal');
   const platformNames=['유튜브','틱톡','샤오홍슈','인스타그램'];
   const checkboxes=await production.getByRole('checkbox').all();
   assert.deepEqual(await Promise.all(checkboxes.slice(0,4).map(box=>box.evaluate(input=>input.parentElement.textContent.trim()))),platformNames);
   assert.equal(await production.getByRole('checkbox',{name:/더우인|타오바오/}).count(),0);
   for(const name of platformNames){
    const checkbox=production.getByRole('checkbox',{name,exact:true});
    assert.equal(await checkbox.isChecked(),name!=='인스타그램');
   }
   await production.getByRole('checkbox',{name:'인스타그램',exact:true}).check();
   const start=production.getByRole('button',{name:'자동생성 시작'});
   for(const name of ['한국어','영어','중국어']){
    const box=languages.getByRole('checkbox',{name,exact:true});
    assert.equal(await box.isChecked(),true);
    await box.uncheck();
   }
   assert.equal(await start.isEnabled(),false);
   for(const name of ['중국어','영어'])await languages.getByRole('checkbox',{name,exact:true}).check();
   await production.getByRole('button',{name:'직접 입력',exact:true}).click();
   await production.getByLabel('직접 입력 주제').fill('무선 청소기');
   await start.click();
   await production.getByText(/자막 미감지 원본 0\/4개 · Commons 추가 0개/).waitFor().catch(async error=>{
    throw new Error(await production.innerText(),{cause:error});
   });
   const searches=fs.readFileSync(path.join(temp,'language-searches.jsonl'),'utf8').trim().split('\n').map(JSON.parse);
   assert.deepEqual(searches.map(([language])=>language),['en','zh','en','zh','en','zh']);
   for(const [language,rows] of searches){
    assert.deepEqual(rows.map(([site])=>site),['유튜브','틱톡','샤오홍슈','인스타']);
    for(const [,query,url] of rows){
     assert.ok(query.startsWith(language==='en'?'cordless vacuum':'无线吸尘器'),query);
     assert.ok(decodeURIComponent(url).includes(query),url);
    }
   }
   const projects=(await(await fetch(base+'/api/projects',{headers})).json()).data;
   const record=projects.find(project=>project.production?.mode==='famous').production;
   assert.equal(record.clearCaptionsOnly,true);
   assert.equal(record.rankOptions.blur,'off');
   assert.deepEqual(record.searchLanguages,['en','zh']);
   console.log('PASS default caption filter, platform order, AI translation and English/Chinese queries across all four platforms');
   await production.getByRole('button',{name:'주제 유형',exact:true}).click();
   await topicType.selectOption('food');
   await languages.getByRole('checkbox',{name:'한국어',exact:true}).check();
   const preview=await fetch(base+'/api/settings/bgm/default-food',{headers});
   assert.equal(preview.ok,true);
   assert.equal(Buffer.from(await preview.arrayBuffer()).subarray(0,4).toString(),'RIFF');
   await start.click();
   const food=production.getByText(/음식·먹거리 랭킹 · 검색 후보/);
   await food.waitFor();
   await production.getByText(/자막 미감지 원본 0\/4개 · Commons 추가 0개/).nth(1).waitFor();
   const added=(await(await fetch(base+'/api/projects',{headers})).json()).data.find(project=>project.production?.category==='food').production;
   const foodSearches=fs.readFileSync(path.join(temp,'language-searches.jsonl'),'utf8').trim().split('\n').slice(searches.length).map(JSON.parse);
   assert.deepEqual(foodSearches.slice(0,3).map(([lang,rows])=>[lang,rows[0][1]]),
    ['ko','en','zh'].map(lang=>[lang,added.theme.queries[lang]]));
   assert.equal(foodSearches[6][1][0][1],added.theme.queries.ko+' 하이라이트');
   assert.equal(foodSearches[7][1][0][1],added.theme.queries.en+' highlights');
   console.log('PASS all topic options, food topic searches in three languages and default music preview');
   return;
  }
  await captionFilter.uncheck();
  await languages.getByRole('checkbox',{name:'영어',exact:true}).uncheck();
  await languages.getByRole('checkbox',{name:'중국어',exact:true}).uncheck();
  if(mode==='partial')await production.getByLabel('TTS 방식').selectOption('local');
  if(mode==='partial')await production.getByLabel('주제 유형').selectOption('funny');
  if(platformCase||mode==='cancel'){
   await production.getByRole('checkbox',{name:'유튜브',exact:true}).uncheck();
   await production.getByRole('checkbox',{name:'샤오홍슈',exact:true}).uncheck();
  }
  await production.getByRole('button',{name:'자동생성 시작'}).click();
  const activity=page.getByRole('region',{name:'작업 진행 상태'});
  const history=activity.getByRole('list',{name:'시간별 진행 기록'});
  await activity.waitFor();
  if(mode==='resume'){
   await history.getByText(/원본 검증 1\/4/).waitFor();
   const exited=once(server,'exit');
   server.kill();
   await exited;
   server=launch('platform');
   let restarted=false;
   for(let i=0;i<80;i++){
    try{if((await fetch(base+'/health',{headers})).ok){restarted=true;break;}}catch{}
    await new Promise(resolve=>setTimeout(resolve,100));
   }
   assert.ok(restarted,'sidecar did not restart');
   await page.goto('about:blank');
   await page.goto(base+'/#token='+token);
   await page.locator('.sidebar').getByRole('button',{name:/바이럴 쇼츠 자동생성/}).click();
   const openHistory=page.getByRole('button',{name:'작업 진행 상태 열기'});
   if(await openHistory.isVisible())await openHistory.click();
   await history.getByText(/원본 확보 이어가기/).waitFor({timeout:15000});
  }
  if(mode==='cancel'){
   await history.getByText(/원본 받기 1\/12/).waitFor();
   await production.getByRole('button',{name:'제작 취소',exact:true}).click();
   await production.getByText(/제작을 취소했습니다/).waitFor();
   const list=(await(await fetch(base+'/api/projects',{headers})).json()).data;
   const project=list.find(p=>p.production?.mode==='famous');
   assert.equal(project.production.state,'cancelled');
   assert.equal(Object.values(project.production.downloads)[0].code,'cancelled');
   assert.ok(!project.render);
   return;
  }
  if(mode==='complete')await production.getByText(/최근 14일 유튜브 검색 표본 · 주제 3개 비교/).waitFor();
  if(mode==='partial'){
   await production.getByText('내장 주제 목록에서 선정했습니다.',{exact:true}).waitFor();
   await production.getByText(/Commons 추가 2개/).waitFor();
   await production.getByText('영상 2개가 더 필요합니다. 채워지면 편집을 시작합니다.').waitFor();
   await production.getByRole('button',{name:'추가 원본 찾기'}).click();
   await production.getByText(/Commons 추가 0개/).waitFor();
   await production.getByText(/편집 가능 2\/4개/).waitFor();
   await history.getByText('편집용 원본 확보 2/4',{exact:true}).waitFor();
   await history.getByText(/틱톡 검색어/).waitFor();
   await history.getByText(/틱톡 · 검색 탭 여는 중/).waitFor();
   await history.getByText(/틱톡 · 검색 완료 · 화면에서 1개 발견 · 후보 1개 저장/).waitFor();
   await history.getByText(/유튜브 · 연결 실패/).waitFor();
   await page.locator('.sidebar').getByRole('button',{name:/편 작업 홈/}).click();
   await activity.getByText(/편집용 원본 2\/4개/).waitFor();
   await activity.getByRole('button',{name:'진행 기록 숨기기'}).click();
   await history.waitFor({state:'detached'});
   await activity.getByRole('button',{name:'진행 기록 보기'}).click();
   await history.getByText(/틱톡 검색어/).waitFor();
   await page.locator('.sidebar').getByRole('button',{name:/바이럴 쇼츠 자동생성/}).click();
   await production.getByRole('button',{name:'후보·원본 파일 연결'}).click();
   await page.locator('input[accept="video/*,image/*"][multiple]').setInputFiles(videos.slice(2));
   await page.locator('.cart').getByText('animal-3',{exact:true}).waitFor();
   await page.getByRole('button',{name:'바이럴 쇼츠 자동생성으로 돌아가기'}).click();
   assert.equal(await production.getByRole('button',{name:'TOP 4 영상 만들기',exact:true}).count(),0);
  }
  await production.getByText('MP4 준비',{exact:true}).waitFor({timeout:60000});
  await history.getByText(/하이라이트 분석 4\/4/).waitFor();
  if(!platformCase)await history.getByText(/Commons · 라이선스·형식 조건 통과/).first().waitFor();
  if(platformCase)await history.getByText(/테스트 원본 삭제/).first().waitFor();
  await history.getByText(/Gemini · 대표 장면 (12|15)장 전송 요청 · 응답 대기/).waitFor();
  await history.getByText(/Gemini · 순위와 자막 응답 확인/).waitFor();
  await history.getByText(/1위 컷 · .*초/).waitFor();
  await history.getByText('MP4 합성 완료',{exact:true}).waitFor();
  const progress=activity.getByRole('progressbar',{name:'전체 진행률'});
  assert.equal(await progress.getAttribute('value'),'100');
  const list=(await(await fetch(base+'/api/projects',{headers})).json()).data;
  assert.equal(list.length,2);
  const project=list.find(p=>p.production?.mode==='famous');
  assert.ok(project.board);
  assert.equal(project.production.category,mode==='partial'?'funny':'animal');
  if(mode==='complete'){
   assert.equal(project.production.theme.id,'cat-surprises');
   assert.deepEqual(project.production.topicSelection,{method:'youtube',windowDays:14,compared:3,samples:2});
   assert.equal(project.title,'고양이의 예상 밖 반응 TOP 4');
  }
  assert.match(project.production.ranked[3].caption,/첫 장면/);
  assert.equal(project.production.rankMessage,undefined);
  assert.equal(project.board.sources.length,platformCase?1:3);
  assert.deepEqual(project.production.ranked.map(x=>x.rank),[4,3,2,1]);
  assert.equal(new Set(project.selection.items.map(x=>x.sha256)).size,4);
  assert.ok(project.timeline.tracks[0].clips.some(x=>x.muteOriginal===false));
  assert.ok(project.timeline.tracks.some(t=>t.id==='music'));
  assert.ok(project.render.thumbnail);
  assert.ok(project.timeline.tracks[0].clips.some(x=>x.muteOriginal===true));
  if(platformCase){
   assert.match(project.seo.description,/www\.tiktok\.com/);
   assert.equal(project.production.ranked.filter(x=>x.orientation==='portrait').length,4);
   assert.ok(project.selection.items.some(x=>x.metadata.orientation==='portrait'&&x.metadata.width>x.metadata.height));
   assert.ok(project.timeline.duration>=35&&project.timeline.duration<=45);
   assert.ok(project.selection.items.every(x=>x.rights_confirmed===0));
  }else assert.match(project.seo.description,/creativecommons.org\/licenses\/by\/4.0/);
  if(mode==='partial')assert.ok(project.script.voiceMode==='sapi'||project.production.voiceMessage);
  assert.ok(project.render.bytes>10000);
  const result=spawnSync(rt.ffprobe,['-v','error','-show_entries','stream=codec_type,width,height','-of','json',
      path.join(temp,'projects',project.id,project.render.path)],{encoding:'utf8'});
  const rendered=JSON.parse(result.stdout).streams;
  assert.ok(rendered.some(s=>s.width===1080&&s.height===1920));
  assert.ok(rendered.some(s=>s.codec_type==='audio'));
  if(platformCase){
   const output=path.join(temp,'projects',project.id,project.render.path);
   const silentCut=project.timeline.tracks[0].clips.find(clip=>clip.muteOriginal);
   const silence=spawnSync(rt.ffmpeg,['-hide_banner','-ss',String(silentCut.start+2),'-i',output,'-t','1',
    '-vn','-af','volumedetect','-f','null','-'],{encoding:'utf8'});
   assert.equal(silence.status,0);
   const average=Number(silence.stderr.match(/mean_volume:\s+(-?\d+(?:\.\d+)?)/)?.[1]);
   assert.ok(average>-55&&average<0,'BGM should be audible during a silent original cut: '+average);
  }
  await production.getByRole('button',{name:'영상 미리보기'}).click();
  await page.getByLabel('완성 영상 미리보기').waitFor();
  await page.waitForFunction(()=>document.querySelector('.famous-video-preview')?.readyState>=1);
  await production.getByRole('button',{name:'게시 예약'}).click();
  const schedule=page.getByRole('region',{name:'YouTube 게시 예약'});
  await schedule.getByRole('button',{name:'무작위 시간 정하기'}).click();
  await schedule.getByText(/예약 초안/).waitFor();
  await history.getByText('YouTube 공개 예약 초안 저장',{exact:true}).waitFor();
  if(mode==='complete'){
   const routes='/api/projects/'+project.id;
   const read=async (path)=> (await (await fetch(base+path,{headers})).json()).data;
   const originalTimeline=await read(routes+'/timeline');
   assert.equal(originalTimeline.presets.edit.rankLayout.y,.50);
   assert.deepEqual(originalTimeline.tracks[1].clips.map(x=>x.rank),[4,3,2,1]);
   await production.getByRole('button',{name:'자막·블러 수정'}).click();
   const editor=page.locator('.rank-editor');
   await editor.getByAltText('자막과 블러를 합성한 미리보기').waitFor();
   await editor.getByRole('button',{name:'왼쪽 위',exact:true}).click();
   await editor.getByLabel('순위 자막 적용 범위').selectOption('all');
   const handle=await editor.getByLabel('순위 자막 위치 조절 영역').boundingBox();
   assert.ok(handle);
   await page.mouse.move(handle.x+20,handle.y+handle.height/2);
   await page.mouse.down();
   await page.mouse.move(handle.x+37,handle.y+handle.height/2+8,{steps:4});
   await page.mouse.up();
   await editor.getByRole('button',{name:'원본 · 블러 영역'}).click();
   const raw=editor.getByAltText('원본 영상 프레임');
   await raw.waitFor();
   const source=await raw.boundingBox();
   assert.ok(source);
   await page.mouse.move(source.x+source.width*.18,source.y+source.height*.70);
   await page.mouse.down();
   await page.mouse.move(source.x+source.width*.80,source.y+source.height*.84,{steps:5});
   await page.mouse.up();
   await editor.getByRole('button',{name:'새 버전 만들기'}).click();
   await editor.getByText(/새 MP4 버전을 만드는 중/).waitFor();
   let updated;
   for(let i=0;i<100;i++){
    updated=await read(routes);
    if(updated.render&&updated.render.path!==project.render.path)break;
    const job=updated.jobs.find(j=>j.id===updated.production.jobId);
    if(job?.status==='failed')throw Error(job.error);
    await new Promise(resolve=>setTimeout(resolve,250));
   }
   assert.notEqual(updated.render?.path,project.render.path);
   assert.ok(updated.render?.thumbnail);
   assert.ok(updated.timeline.presets.edit.rankLayout.x>.06);
   assert.ok(updated.timeline.tracks[0].clips[0].filters.some(f=>f.origin==='manual'&&f.w>.50));
   assert.deepEqual(updated.timeline.tracks.find(t=>t.id==='music'),originalTimeline.tracks.find(t=>t.id==='music'));
   const prior=await fetch(base+routes+'/render-version/'+project.render.id,{headers});
   assert.ok(prior.ok&&(await prior.arrayBuffer()).byteLength>10000);
   const stale=await fetch(base+routes+'/rank-edit',{method:'POST',headers:{...headers,'Content-Type':'application/json'},
    body:JSON.stringify({clipId:'v0',revision:'stale'})});
   assert.equal((await stale.json()).ok,false);
  }
 }finally{
  await context.close();
  server.kill();
 }
}
(async()=>{
 const {browserRuntime,browserBinary}=await import('../tools/browser-search.mjs');
 const browser=await browserRuntime().chromium.launch({executablePath:browserBinary(),headless:true});
 try{
  await test('languages',browser);
  if(process.argv.includes('--languages-only'))return;
  await test('complete',browser);
  await test('partial',browser);
  await test('platform',browser);
  await test('cancel',browser);
  await test('resume',browser);
  console.log('PASS platform candidates, download failure recovery, cancellation and restart, portrait selection, scene evidence, BGM, preview and reservation');
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1});
