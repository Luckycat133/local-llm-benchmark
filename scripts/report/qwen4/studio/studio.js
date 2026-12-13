'use strict';
// Original, unedited user inputs, in the same order as the local runs.
const prompts = {
  "01": "用three.js+html生成海洋风景画，越真实越好。",
  "02": "请制作一个高级感的无线耳机产品落地页，包含响应式布局、滚动动效、颜色切换、产品亮点和清晰的购买区域，并确保桌面端与手机端都能正常使用。",
  "04": "制作一个可以玩的电影式网页：一列微型列车从卧室桌面出发，依次穿过暴雨森林、发光深海、巨型赛博城市和宇宙空间，滚动控制旅程，所有世界在同一个镜头中无缝变形衔接。",
  "05": "制作一座“从未存在过的机械生命博物馆”，里面陈列会呼吸、捕食、繁殖和衰老的机械生物，用户可以靠近观察、触碰并改变它们，展厅之间以不可能空间连续变形。",
  "06": "制作一个数字生命实验室，用户通过调节光、温度、重力、声音和时间创造独一无二的生物，看它从细胞孵化、学习游动、形成族群并在空间中留下发光轨迹。",
  "07": "制作一个存在于透明水滴中的微型未来城市，用户可以旋转观察，并改变昼夜、天气和时间流速，看城市从荒地逐渐生长、亮灯、通车并经历暴风雨。",
  "08": "制作一颗漂浮在黑暗中的孤独星球，它会根据用户的鼠标、停留时间和选择做梦，每次梦境都会让地表、天空、生物和声音发生完全不同的变化。",
  "05r2": "这是基于第 1 轮成品源码的第 2 轮迭代。\n\n原任务要求：制作一座“从未存在过的机械生命博物馆”，里面陈列会呼吸、捕食、繁殖和衰老的机械生物，用户可以靠近观察、触碰并改变它们，展厅之间以不可能空间连续变形。\n\n当前工作区已包含第 1 轮实现的完整代码。第 1 轮独立渲染与交互验收评级为「部分」，具体观察结论如下：\n- 可入馆并用WASD移动，从呼吸回廊穿门到捕食深渊；场景、生物与展签实际显示。\n- 基因改刻有明确反馈，观察到自然出现第2代幼体，衰老数值随时间增加。\n- 缺少手机触控移动与环视控件；本轮没有充分验证全部捕食、手动催殖及死亡转标本链路，不能把按键已发送当作这些行为已通过。\n\n第 1 轮实测交互记录：\n- 入馆取得指针锁定，W前进12秒完成A厅到B厅转换。\n- G操作出现“基因改刻完成”反馈。\n- 约30秒观察中出现generation=1幼体；只读状态核对自然衰老增量。\n- 手机触摸可进入渲染场景，但没有触屏导航控件。\n\n请先阅读现有代码并实际运行检查，保留已正常运行的功能与交互，针对上述未满足或薄弱之处完成第 2 轮迭代优化，并确保 `npm run build` 通过、桌面端与移动端页面无报错且效果完整。",
  "08r2": "这是基于第 1 轮成品源码的第 2 轮迭代。\n\n原任务要求：制作一颗漂浮在黑暗中的孤独星球，它会根据用户的鼠标、停留时间和选择做梦，每次梦境都会让地表、天空、生物和声音发生完全不同的变化。\n\n当前工作区已包含第 1 轮实现的完整代码。第 1 轮独立渲染与交互验收评级为「部分」，具体观察结论如下：\n- 进入、鼠标扰动、选择梦境、停留自动做梦均有响应，手机也能触摸选择。\n- 观察到梦境计数与主题改变，地形起伏、配色和粒子表现发生变化。\n- 各梦境仍大量共用球体与抽象粒子表达，尚未达到各类地表、生物和天空完全不同的丰富程度；声音切换控件已操作，实际听感未独立验收。\n\n第 1 轮实测交互记录：\n- 进入后移动鼠标并选择两次梦境，主题名和画面随之改变。\n- 静置12秒触发自动梦境，累计梦境数继续增加。\n- 操作声音切换；手机触摸梦境选项成功。\n\n请先阅读现有代码并实际运行检查，保留已正常运行的功能与交互，针对上述未满足或薄弱之处完成第 2 轮迭代优化，并确保 `npm run build` 通过、桌面端与移动端页面无报错且效果完整。"
};
const extra = window.STUDIO_EXTRA || {};
const $ = selector => document.querySelector(selector);
const projects = {
  '01':['海洋风景','拖动画面环视，滚轮缩放。展开参数面板，调节海天光影。','拖动视角，调节光照'],
  '02':['无线耳机','向下滚动，试换耳机颜色，再到购买区调整数量，查看总价。','换配色，调整购买数量'],
  '04':['一镜五世界','向下滚动或上滑，让列车穿过五幕。回滚也能倒着走。','滚动推进列车旅程'],
  '05':['机械生命博物馆','点击入馆，用 WASD 移动，鼠标环视，F 喂食，Esc 释放鼠标。触屏操控请选续改版。','入馆探索，与机械生物互动'],
  '06':['数字生命实验室','调整光照和温度，改变时间流速，观察种群变化。','改变环境，观察生命演化'],
  '07':['水滴城市','拖动水滴转动城市，选择雷暴，调快时间，观察城市生长和灯光变化。','改变天气和时间流速'],
  '08':['做梦的星球','点击进入梦境，移动鼠标后停留，或直接选梦。点扬声器开关声音。','扰动星球，切换梦境']
};
const guidance = {
  '04-unsloth':'滚动或拖动推进。H 鸣笛，A 自动驾驶，R 回到起点。',
  '04-oq4e':'先点入口，再滚动或上滑。可切换自动巡航和声音。',
  '04-done':'滚动穿梭，或点进度条中的章节跳转。',
  '04-inco':'滚动推进旅程，点击画面鸣笛。',
  '04-standard':'原作第一帧报错，会停在 100%。切换上方版本即可体验能运行的列车。',
  '05r2':'入馆后，WASD 移动、鼠标环视，Esc 释放。触屏左半边移动，右半边环视。'
};
const models = {unsloth:'Unsloth', oq4e:'oQ4e', done:'Donedynamics',standard:'MLX 普通 4bit'};
const items = new Map();
for (const x of [
  {
    "id": "01-threejs-ocean",
    "desktop": "assets/shots/r1-01-threejs-ocean-desktop.png"
  },
  {
    "id": "02-product-landing",
    "desktop": "assets/shots/r1-02-product-landing-desktop.png"
  },
  {
    "id": "04-one-take-worlds",
    "desktop": "assets/shots/r1-04-one-take-worlds-desktop.png"
  },
  {
    "id": "05-mechanical-life-museum",
    "desktop": "assets/shots/r1-05-mechanical-life-museum-desktop.png"
  },
  {
    "id": "06-digital-life-lab",
    "desktop": "assets/shots/r1-06-digital-life-lab-desktop.png"
  },
  {
    "id": "07-droplet-city",
    "desktop": "assets/shots/r1-07-droplet-city-desktop.png"
  },
  {
    "id": "08-dreaming-planet",
    "desktop": "assets/shots/r1-08-dreaming-planet-desktop.png"
  }
]) {
  const id=x.id.slice(0,2);
  if (!projects[id]) continue;
  items.set(id,{id,project:id,label:'首轮 · oQ4e',image:x.desktop});
  if (['01','04'].includes(id)) {
    for (const [key,model] of Object.entries(models)) {
      const code=id+'-'+key;
      items.set(code,{id:code,project:id,label:model+' · RadixArk',image:'assets/'+code+'.jpg'});
    }
    if (extra.inco) {
      const code=id+'-inco';
      items.set(code,{id:code,project:id,label:'Unsloth · Inco',image:extra.incoImages?.[code]||''});
    }
  }
  if (['05','08'].includes(id)) {
    const code=id+'r2';
    items.set(code,{id:code,project:id,label:'反馈续改 · oQ4e',image:x.desktop.replace('/r1-','/r2-')});
  }
}
if (extra.backrooms) {
  const game=extra.backrooms;
  projects['09']=[game.title||'后室',game.tip||'点画面开始，按游戏内说明操作。Esc 可释放鼠标。',game.caption||'加测 · 独立游戏'];
  prompts['09']=game.prompt||'';
  items.set('09',{id:'09',project:'09',label:'首版 · 末门故障',image:game.image||''});
}
if (extra.backrooms?.feedback) {
  const game=extra.backrooms;
  items.set('09r2',{id:'09r2',project:'09',label:'续改版 · 脚本验证主线',image:'assets/09r2.jpg'});
  guidance['09r2']='建议选「新的坠落」。点击画面锁定鼠标，WASD 移动，E 互动，H 帮助，Esc 释放。两版共用本地存档。';
  prompts['09r2']=prompts['09']+'\n\n续改反馈\n'+game.feedback;
}
const tabs = {
  all:'全部作品',
  quant:'四种量化',
  ...(extra.inco?{draft:'两种草稿'}:{}),
  revision:'反馈续改'
};
function element(tag,cls,txt) {
  const el=document.createElement(tag);
  if (cls) el.className=cls;
  if (txt) el.textContent=txt;
  return el;
}
function card(item,title,caption) {
  const b=element('button');
  b.type='button';
  b.dataset.demo=item.id;
  b.addEventListener('click',()=>openWork(item.id));
  const imgEl=element('span','image');
  const noImage=()=>{
    imgEl.classList.add('blank');
    imgEl.replaceChildren(item.id==='09'?'后室':projects[item.project][0]);
  };
  if (item.image) {
    const img=element('img');
    img.alt='';
    img.draggable=false;
    img.onerror=noImage;
    img.src=item.image;
    imgEl.append(img);
  } else noImage();
  b.append(imgEl,element('span','label',title),element('span','caption'+(item.id==='04-standard'?' warn':''),caption));
  return b;
}
const toTop=()=>window.scrollTo(0,0);
let tab='all';
function drawGallery(key) {
  tab=key;
  const container=$('#sets');
  container.replaceChildren();
  for (const el of $('#tabs').children) el.setAttribute('aria-pressed',el.dataset.group===key);
  const addSet=(cols,title,subtitle)=>{
    const section=element('section');
    if(title){
      const row=element('div','row');
      row.append(element('h2','',title),element('p','',subtitle));
      section.append(row);
    }
    const grid=element('div','grid');
    if(cols===2) grid.classList.add('pair');
    section.append(grid);
    container.append(section);
    return grid;
  };
  if (key==='all') {
    const g=addSet(4);
    for(const [id,[title,,caption]] of Object.entries(projects)) g.append(card(items.get(id==='09'&&items.has('09r2')?'09r2':id),title,caption));
  } else if (key==='revision') {
    for (const id of (items.has('09r2')?['05','08','09']:['05','08'])) {
      const g=addSet(2,projects[id][0],id==='05'?'比较手机移动和环视':id==='09'?'办公室密码与最后一扇门':'比较不同梦境的地表、天空和生物');
      for (const s of ['','r2']) g.append(card(items.get(id+s),s?'续改':'首轮',id==='09'?(s?'六层主线联测通过':'末门无法打开'):(s?'在原项目基础上修改':'从空白工程开始')));
    }
  } else {
    for (const id of ['01','04']) {
      const comp=key==='draft';
      const g=addSet(comp?2:4,projects[id][0],comp?'主模型固定为 Unsloth':'草稿固定为 RadixArk');
      for (const model of comp?['unsloth','inco']:Object.keys(models)) {
        const code=id+'-'+model;
        const title=comp?(model==='inco'?'Inco':'RadixArk'):models[model];
        g.append(card(items.get(code),title,code==='04-standard'?'原作停在加载页，可现场复现':projects[id][2]));
      }
    }
  }
}
for (const [key,title] of Object.entries(tabs)){
  const button=element('button','',title);
  button.type='button';
  button.dataset.group=key;
  button.addEventListener('click',()=>drawGallery(key));
  $('#tabs').append(button);
}
drawGallery('all');
for(const [id,[title]] of Object.entries(projects)) $('#project').add(new Option(title,id));
const sizes = {fit:null,tall:[390,844],wide:[844,390]};
let size='fit',current=null,scroll=0;
const viewer=$('#viewer'),lobby=$('#lobby'),stage=$('#stage'),viewport=$('#viewport');
function resize(){
  if (!current) return;
  if (size==='fit') {
    viewport.style.cssText='';
  } else {
    const [w,h]=sizes[size],W=stage.clientWidth,H=stage.clientHeight;
    const ratio=Math.min(1,W/w,H/h);
    viewport.style.cssText='width:'+w+'px;height:'+h+'px;transform:translate('+Math.round((W-w*ratio)/2)+'px,'+Math.round((H-h*ratio)/2)+'px) scale('+ratio+')';
  }
}
new ResizeObserver(resize).observe(stage);
function viewMode(mode) {
  size=mode;
  for (const el of $('#views').children) el.setAttribute('aria-pressed',el.dataset.size===mode);
  resize();
}
function release() {
  if (document.pointerLockElement) document.exitPointerLock?.();
  viewport.replaceChildren();
}
function loadFrame(){
  release();
  const frame=element('iframe');
  frame.title=projects[current.project][0]+' · '+current.label;
  frame.allow='autoplay; fullscreen';
  frame.allowFullscreen=true;
  frame.src='./demos/'+current.id+'.html';
  $('#native').href=frame.src;
  viewport.append(frame);
  frame.focus({preventScroll:true});
}
function openWork(id){
  const item=items.get(id);
  if(!item) return;
  if(!current) scroll=window.scrollY;
  current=item;
  const versions=[...items.values()].filter(x=>x.project===item.project);
  $('#project').value=item.project;
  $('#variant').replaceChildren(...versions.map(x=>new Option(x.label,x.id)));
  $('#variant').value=id;
  $('#variant').disabled=versions.length===1;
  $('#tip').textContent=guidance[id]||projects[item.project][1];
  $('#tip').classList.toggle('warning',id==='04-standard');
  $('#prompt').hidden=!prompts[item.project];
  document.title=projects[item.project][0]+' · '+item.label+' · Qwen4';
  document.body.classList.add('playing');
  lobby.hidden=true;viewer.hidden=false;
  toTop();
  resize();
  loadFrame();
  if(location.hash!=='#'+id)history.replaceState(null,'','#'+id);
}
function home(){
  release();
  if($('#brief').open) $('#brief').close();
  viewer.classList.remove('folded');
  document.body.classList.remove('playing');
  current=null;
  viewer.hidden=true;lobby.hidden=false;
  viewMode('fit');
  document.title='前端体验 · Qwen4';
  if(location.hash) history.replaceState(null,'','#');
  window.scrollTo(0,scroll);
}
function route(){
  const id=location.hash.slice(1);
  if(items.has(id)) openWork(id);
  else if(current) home();
}
$('#variant').onchange=e=>openWork(e.target.value);
$('#project').onchange=e=>{
  const base=e.target.value;
  const alt=base+current.id.slice(2);
  openWork(items.has(alt)?alt:base);
};
$('#reset').onclick=loadFrame;
$('#home').onclick=home;
for(const b of $('#views').children) b.onclick=()=>viewMode(b.dataset.size);
$('#fold').onclick=()=>viewer.classList.add('folded');
$('#restore').onclick=()=>viewer.classList.remove('folded');
const promptPanel=$('#brief');
$('#prompt').onclick=()=>{
  const {id,project,label}=current;
  $('#brief-title').textContent=projects[project][0]+' · '+label;
  $('#text').textContent=prompts[id]||prompts[project];
  $('#details').textContent=size==='fit'?'当前视口随窗口大小变化。点击「手机」或「横屏」可检查作品的移动端布局。':'当前视口为 '+sizes[size].join(' × ')+'。视口切换只改变尺寸，触控体验需在触摸屏上验证。';
  promptPanel.showModal();
  promptPanel.scrollTop=0;
};
promptPanel.onclick=e=>{if(e.target===promptPanel)promptPanel.close()};
$('#full').onclick=async()=>{
  try {
    if(document.fullscreenElement)await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  }catch {
    $('#tip').textContent='此浏览器未开放页面全屏。请点「独立打开」或使用浏览器的全屏功能。';
  }
};
document.addEventListener('fullscreenchange',()=>$('#full').textContent=document.fullscreenElement?'退出全屏':'全屏');
window.addEventListener('hashchange',route);
window.addEventListener('pagehide',release);
window.addEventListener('pageshow',e=>{if(e.persisted&&current)loadFrame()});
route();
