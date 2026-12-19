<script setup>
import { ref } from "vue";
import { Eye, EyeOff, UserRound, LockKeyhole, ArrowRight, LoaderCircle, CircleAlert } from "lucide-vue-next";
const props = defineProps({ busy:Boolean, error:String, run:Function });
const username=ref("admin"), password=ref(""), visible=ref(false);
async function login(){
  if(props.busy) return;
  if(await props.run("login",{username:username.value.trim(),password:password.value})) password.value="";
}

// Isometric warehouse. Faces are painted from the rear of each assembly forward.
const point=(x,y,z=0)=>[375+(x-y)*.88, 133+(x+y)*.44-z];
const shapes=[];
function line(points, stroke, width=1, opacity=1) {
  shapes.push({d:"M"+points.map(p=>point(...p)).join("L"),stroke,width,opacity,fill:"none"});
}
const palettes={
  slab:["#343974","#242a60","#171e4d"],
  deck:["#474da0","#292f75","#1f275b"],
  frame:["#b6c9ff","#789afa","#4353ab"],
  beam:["#e1ecff","#a2bbff","#6177e5"],
  carton:["#bdccff","#899ff6","#626fda"],
  purple:["#b39aff","#8967ec","#6645c6"],
  white:["#f3f8ff","#cfdeff","#93aef2"],
  mint:["#a5fffa","#5de5e3","#35a8cf"],
  orange:["#ffe1a8","#ffb877","#ec8965"],
  dark:["#5b63ae","#3f488f","#232c65"],
  wheel:["#505b8d","#202752","#101739"],
};
function box(x,y,z,w,l,h,key){
  const c=palettes[key], a=point(x,y,z+h),b=point(x+w,y,z+h),d=point(x,y+l,z+h),e=point(x+w,y+l,z+h);
  function face(pts,fill){shapes.push({d:"M"+pts.join("L")+"Z",stroke:fill,width:.6,fill});}
  face([d,e,point(x+w,y+l,z),point(x,y+l,z)],c[1]);
  face([b,e,point(x+w,y+l,z),point(x+w,y,z)],c[2]);
  face([a,b,e,d],c[0]);
}
function parcel(x,y,z,s,key="carton"){
  const h=s*.87;
  box(x,y,z,s,s,h,key);
  line([[x+s*.5,y,z+h+.3],[x+s*.5,y+s,z+h+.3],[x+s*.5,y+s,z+h*.62]],"#fff",s*.13,.63);
  line([[x+s*.13,y+s,z+h*.3],[x+s*.36,y+s,z+h*.3]],"#fff",s*.1,.78);
}
box(-4,-4,-27,388,388,14,"slab");
box(-2,-2,-14,384,384,3,"frame");
box(0,0,-11,380,380,11,"deck");
for(let i=0;i<=380;i+=20){
  line([[i,0],[i,380]],"#bccaff",.65,.18);
  line([[0,i],[380,i]],"#bccaff",.65,.18);
}
for(let i=0;i<4;i++){
  line([[27+i*87,380,-6],[44+i*87,380,-6]],"#9afcff",2);
  line([[380,27+i*87,-6],[380,44+i*87,-6]],"#9afcff",2);
}
const ground=shapes.splice(0);
const paths=[
 [[95,12],[95,165],[265,165],[265,342],[62,342]],
 [[14,260],[128,260],[128,227],[341,227],[341,42]],
].map(pts=>"M"+pts.map(p=>point(...p)).join("L"));
function rack(x,y,n,rows,seed){
  const w=n*39;
  box(x-2,y-1,0,w+6,43,4,"slab");
  for(let i=0;i<=n;i++)box(x+39*i,y,4,3,3,rows*40+6,"frame");
  for(let j=0;j<rows;j++){
    const z=5+j*40;
    box(x,y,z,w+3,38,4,"beam");
    for(let i=0;i<n;i++){
      const v=(i*3+j*5+seed)%10;
      if(v!==4)parcel(x+i*39+6,y+5,z+5,28,["white","carton","purple","white","carton","mint","carton","white","orange","carton"][v]);
    }
  }
  for(let i=0;i<=n;i++)box(x+39*i,y+36,3,3,4,rows*40+5,"frame");
  box(x,y,rows*40+5,w+3,40,4,"beam");
  for(let j=0;j<rows;j++) line([[x+w+3,y,j*40+8],[x+w+3,y+38,j*40+43]],"#bccaff",2,.8);
}
rack(122,14,5,3,0);
rack(122,84,4,2,3);
rack(17,114,1,2,5);
rack(17,175,1,2,1);
// Transfer belt and cartons.
for(let i=0;i<5;i++)box(28+i*39,289,0,6,34,21,"dark");
box(17,285,20,191,40,6,"wheel");
for(let i=0;i<31;i++)box(19+i*6,287,26,4,34,2,"frame");
for(const y of [285,323])box(16,y,24,194,3,7,"beam");
parcel(32,290,29,29,"mint");
parcel(98,290,29,29,"white");
parcel(156,290,29,29,"orange");
for(const [x,y] of [[296,100],[296,139],[296,178]]){
  box(x,y,1,37,37,4,"dark");
  parcel(x+2,y+2,6,32,"carton");parcel(x+2,y+2,35,32,"white");
}
// Electric forklift.
box(158,189,2,69,31,5,"slab");
for(const x of [165,186]) box(x,181,4,4,39,3,"beam");
box(157,205,4,37,53,16,"orange");
box(158,238,20,36,19,17,"orange");
box(164,229,20,23,8,19,"wheel");
for(const x of [157,191]) for(const y of [210,238])box(x,y,20,3,3,38,"wheel");
box(155,207,56,41,38,5,"orange");
for(const x of [158,188])box(x,202,5,4,4,65,"wheel");
for(const y of [207,243]) {
  box(189,y,1,9,14,14,"wheel");box(198,y+4,5,1,6,6,"frame");
}
box(158,258,18,35,2,4,"beam");
for(const x of [158,187])box(x,258,23,6,2,4,"mint");
for(const x of [286,323])for(const y of [274,311]){
  parcel(x,y,1,33,"purple");
  if(y===274)parcel(x,y,31,33,x===286?"mint":"white");
}
</script>

<template>
<div class="gate">
  <section class="scene">
    <div class="brand"><img alt="" width="39" height="39" src="/brand.svg"/>云仓 ERP</div>
    <div class="copy"><h1>从订单到交付，<br/>每一步都<span>清晰可见。</span></h1>
      <p>采购、生产、仓储与销售，在一个工作台协同。</p></div>
    <svg class="city" viewBox="0 0 750 530" aria-hidden="true">
      <defs>
        <radialGradient id="floor"><stop stop-color="#8290ff" stop-opacity=".64"/><stop offset="1" stop-color="#777aff" stop-opacity="0"/></radialGradient>
        <pattern id="plane" width="70" height="35" patternUnits="userSpaceOnUse"><path d="M0 17.5L35 0L70 17.5L35 35Z" fill="none" stroke="#b2c0ff" opacity=".16"/></pattern>
        <filter id="glow"><feGaussianBlur stdDeviation="4"/></filter>
      </defs>
      <ellipse cx="378" cy="323" rx="370" ry="207" fill="url(#floor)"/>
      <path d="M-80 285L364 65L829 290L379 519Z" fill="url(#plane)"/>
      <path v-for="(s,i) in ground" :key="'floor'+i" :d="s.d" :fill="s.fill" :stroke="s.stroke" :stroke-width="s.width" :opacity="s.opacity" stroke-linejoin="round"/>
      <g v-for="(d,i) in paths" :key="d">
        <path :d="d" fill="none" stroke="#5ef6ff" stroke-width="5" filter="url(#glow)"/>
        <path :d="d" fill="none" stroke="#86faff" stroke-width="1.5"/>
        <path class="flow" :d="d" fill="none" stroke="white" stroke-width="3" stroke-dasharray="10 100" stroke-linecap="round"/>
      </g>
      <path v-for="(s,i) in shapes" :key="i" :d="s.d" :fill="s.fill" :stroke="s.stroke" :stroke-width="s.width" :opacity="s.opacity" stroke-linejoin="round"/>
      <g v-for="(p,i) in [[196,155],[540,94],[668,250],[293,427],[89,235]]" :transform="'translate('+p+')'">
        <path d="M0 0v-38" stroke="#a6ebff" stroke-dasharray="3 3"/>
        <circle cy="-38" r="10" fill="#73ffff" opacity=".5" filter="url(#glow)"/>
        <circle class="pulse" cy="-38" r="4" fill="#ceffff" :style="{animationDelay:i*.45+'s'}"/>
      </g>
    </svg>
    <div class="legend"><span/>云仓企业管理系统</div>
  </section>
  <section class="entry">
    <div class="panel">
      <div class="kicker">YUNCANG ERP</div>
      <h2>欢迎回来</h2>
      <p>登录云仓，进入你的工作台</p>
      <form @submit.prevent="login">
        <label for="gate-account">账号</label>
        <div class="field"><UserRound/><input id="gate-account" autocomplete="username" placeholder="请输入账号" v-model="username" required maxlength="40"/></div>
        <label for="gate-password">密码</label>
        <div class="field"><LockKeyhole/><input id="gate-password" autocomplete="current-password" :type="visible?'text':'password'" placeholder="请输入密码" v-model="password" required/>
          <span role="button" tabindex="0" :aria-label="visible?'隐藏密码':'显示密码'" @click="visible=!visible" @keydown.enter.prevent="visible=!visible" @keydown.space.prevent="visible=!visible"><EyeOff v-if="visible"/><Eye v-else/></span>
        </div>
        <div class="feedback" role="alert"><template v-if="error"><CircleAlert/>{{error}}</template></div>
        <button type="submit" :disabled="busy||!username.trim()"><LoaderCircle v-if="busy" class="spin"/>{{busy?'正在登录…':'登录'}}<ArrowRight v-if="!busy"/></button>
      </form>
    </div>
  </section>
</div>
</template>

<style scoped>
.gate{min-height:100vh;min-height:100dvh;display:grid;grid-template-columns:55% 45%;background:#fff;color:#152042;font-family:Inter,"Microsoft YaHei",sans-serif}
.scene{position:relative;isolation:isolate;overflow:hidden;display:flex;flex-direction:column;min-width:0;padding:clamp(30px,5vh,70px) 8% 4vh;background:radial-gradient(ellipse at 84% 64%,#5551d2,transparent 61%),radial-gradient(ellipse at 22% 98%,#254d9d,transparent 60%),linear-gradient(140deg,#101836,#222769 54%,#32348a);color:white}
.scene:before{content:"";position:absolute;inset:0;background-image:radial-gradient(#d2dfff 1px,transparent 1px);background-size:28px 28px;opacity:.1;mask-image:linear-gradient(125deg,transparent 20%,black);z-index:-1}
.brand,.legend{display:flex;align-items:center;gap:12px}
.brand{font-size:24px;letter-spacing:.5px;font-weight:700}
.brand span{background:linear-gradient(145deg,#9b94ff,#5a52e5);padding:8px;border-radius:13px;box-shadow:inset 0 1px 1px #ffffff63,0 4px 16px #08093b2e}
.brand svg{width:27px;height:27px}
.copy{margin-top:clamp(26px,6vh,90px);animation:arrive .72s ease-out}
.copy h1{display:block;font-size:clamp(34px,min(3.3vw,5.2vh),66px);line-height:1.33;letter-spacing:1px;color:white}
.copy h1 span{display:inline;color:#93eaff}
.gate p{margin:14px 0 0;line-height:1.75}
.copy p{color:#c8d2ff;font-size:clamp(14px,1.12vw,18px)}
.city{display:block;width:117%;margin:auto -8.5%;height:clamp(310px,55vh,760px);overflow:visible;animation:arrive .9s ease-out}
.flow{animation:route 4s linear infinite}
.pulse{animation:shine 2.5s ease-in-out infinite}
.legend{font-size:13px;color:#ccd6ff;letter-spacing:1px}
.legend span{height:7px;width:7px;border-radius:50%;background:#79ebe5;box-shadow:0 0 12px #68e8ff}
.entry{display:grid;place-items:center;padding:44px 10%}
.panel{width:min(100%,390px);animation:arrive .65s ease-out}
.kicker{color:#5146e5;font-size:12px;font-weight:700;letter-spacing:2.4px;display:flex;align-items:center;gap:10px}
.kicker:before{content:"";width:26px;height:3px;border-radius:4px;background:#5146e5}
.gate .panel h2{display:block;margin:18px 0 0;padding:0;font-size:36px;letter-spacing:1px}
.panel p{color:#738099;font-size:15px;margin:10px 0 34px}
.panel label{display:block;font-size:14px;font-weight:600;margin:22px 0 9px;color:#293554}
.field{display:flex;align-items:center;gap:13px;height:54px;border:1px solid #d9dfed;border-radius:12px;padding:0 16px;color:#8490ac;background:#fbfcff;transition:.2s}
.field:focus-within{color:#5146e5;background:#fff;border-color:#655bee;box-shadow:0 0 0 4px #5146e517}
.field input{flex:1;width:0;min-width:0;max-width:none;outline:none;border:none;padding:0;background:transparent;color:#192445;font-size:16px;height:100%}
.field input::placeholder{color:#9aa4ba;font-size:14px}
.field span{cursor:pointer;padding:8px;margin-right:-8px}
.field span:hover{color:#5146e5}
.field svg,.panel button svg{width:20px;height:20px}
.feedback{height:38px;display:flex;align-items:center;gap:6px;font-size:13px;color:#c43753}
.panel button{justify-content:center;width:100%;gap:14px;border-radius:12px;min-height:54px;background:linear-gradient(110deg,#5a4ef2,#473dd9);color:white;font-size:16px;font-weight:600;box-shadow:0 10px 25px #5146e52e;transition:transform .2s,box-shadow .2s}
.panel button:hover:not(:disabled){transform:translateY(-2px);box-shadow:0 13px 28px #5146e545}
.panel button:disabled{cursor:wait}
.spin{animation:spin .95s linear infinite}
@keyframes route{to{stroke-dashoffset:-220}}
@keyframes shine{50%{opacity:.2}}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes arrive{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
@media(max-width:850px){.gate{grid-template-columns:1fr;grid-template-rows:auto 1fr}.scene{padding:25px 7%;min-height:175px}.brand{font-size:19px}.brand span{padding:6px}.brand svg{width:21px;height:21px}.copy{margin-top:16px}.copy h1{font-size:clamp(18px,4.5vw,27px)}.city{position:absolute;width:46%;height:94%;top:4%;right:-1%;margin:0}.legend,.copy p,.kicker{display:none}.entry{padding:34px 7%}.gate .panel h2{font-size:29px;margin:0}}
@media(prefers-reduced-motion:reduce){.gate *{animation:none!important;transition:none!important}}
</style>
