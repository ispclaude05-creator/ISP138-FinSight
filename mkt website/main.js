const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const still = matchMedia("(prefers-reduced-motion: reduce)");
const hover = matchMedia("(hover: hover) and (pointer: fine)");
const clamp = v => Math.min(1, Math.max(0, v));

/* ---------- navigation ---------- */
const nav = $(".nav"), menu = $("#menu"), burger = $(".burger");
const setMenu = open => { menu.classList.toggle("open", open); burger.setAttribute("aria-expanded", open); };
burger.onclick = () => setMenu(!menu.classList.contains("open"));
menu.onclick = e => { if (e.target.closest("a")) setMenu(false); };
addEventListener("keydown", e => { if (e.key === "Escape" && menu.classList.contains("open")) { setMenu(false); burger.focus(); } });
document.addEventListener("click", e => { if (!e.target.closest(".nav")) setMenu(false); });

/* ---------- hero cards and agent nodes: hover, focus or tap one to light its path ---------- */
const CAPTIONS = {income: "Income: what comes in.", expenses: "Expenses: what has to go out.", goals: "Goals: what you’re working towards.", savings: "Savings: what you keep for later."};
function lightable(root, itemSel, onChange = () => {}) {
  const items = $$(itemSel, root); let pinned = null, over = null;
  const paint = () => {
    const key = over || pinned;
    root.classList.toggle("lit", !!key);
    $$("[data-for]", root).forEach(p => p.classList.toggle("on", p.dataset.for === key));
    items.forEach(i => { i.classList.toggle("on", i.dataset.key === key); i.setAttribute("aria-pressed", i.dataset.key === pinned); });
    onChange(key);
  };
  items.forEach(i => {
    const enter = () => { over = i.dataset.key; paint(); }, leave = () => { over = null; paint(); };
    i.addEventListener("pointerenter", e => e.pointerType === "mouse" && enter());
    i.addEventListener("pointerleave", e => e.pointerType === "mouse" && leave());
    i.addEventListener("focus", () => i.matches(":focus-visible") && enter());
    i.addEventListener("blur", leave);
    i.addEventListener("click", () => { pinned = pinned === i.dataset.key ? null : i.dataset.key; paint(); });
  });
  document.addEventListener("click", e => { if (pinned && !e.target.closest(itemSel)) { pinned = null; paint(); } });
}
const caption = $(".caption"), captionRest = caption.textContent;
lightable($(".stage"), ".card", k => { const t = CAPTIONS[k] || captionRest; if (caption.textContent !== t) caption.textContent = t; });
lightable($(".net"), ".node");

/* ---------- what-ifs. Every figure is output from FinSight's own engine on one synthetic profile; test_site.py re-runs it. ---------- */
const LEFT = "Left over each month, now", SAFE = "Safe to spend this month, now";
const WHATIF = {
  raise:  {setup: "A 15% raise, with a move to Bengaluru", metric: LEFT, a: 21000, b: 22950, so: "Rent and living costs rise too, so most of the raise is already spoken for. The Japan trip arrives in Jan 2028 instead of Mar."},
  loan:   {setup: "A ₹20 lakh loan at 8.5% over 20 years", metric: LEFT, a: 21000, b: 3644, so: "The new EMI takes most of what was left. The emergency fund slips from Jun 2027 to May 2029, 18 months past its date."},
  sip:    {setup: "Pausing a ₹7,500 monthly SIP", metric: LEFT, a: 21000, b: 28500, so: "Goals arrive sooner: the Japan trip moves from Mar 2028 to Nov 2027. The trade-off is what that SIP would have been building."},
  buy:    {setup: "A ₹90,000 laptop by May 2027", metric: SAFE, a: 25018, b: 10236, so: "Hitting every date leaves far less to spend. At the current pace, the Japan trip lands in Jul 2028, a month late."},
  target: {setup: "Raising the Japan fund to ₹2,50,000", metric: SAFE, a: 25018, b: 21524, so: "About ₹3,500 less to spend each month, and the trip is still reachable by its Jun 2028 date."},
};
const rupee = n => "₹" + n.toLocaleString("en-IN");
$(".chips").onclick = e => {
  const btn = e.target.closest("button"); if (!btn) return;
  $$(".chips button").forEach(b => b.setAttribute("aria-pressed", b === btn));
  const w = WHATIF[btn.dataset.if];
  $("#w-setup").textContent = w.setup; $("#w-metric").textContent = w.metric; $("#w-so").textContent = w.so;
  for (const k of ["a", "b"]) { $("#w-" + k).textContent = rupee(w[k]); $("#w-b" + k).style.setProperty("--w", w[k] / 28500 * 100 + "%"); }
};

/* ---------- walkthrough dialog ---------- */
const dialog = $("#walkthrough");
$("[data-open=walkthrough]").onclick = () => dialog.showModal();
dialog.onclick = e => { if (e.target === dialog) dialog.close(); };
dialog.addEventListener("close", () => $("video", dialog)?.pause());

/* ---------- reveal, and pause loops that are off screen ---------- */
// root: document, because browsers ignore rootMargin inside a cross-origin frame without it
const seen = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); seen.unobserve(e.target); } }), {root: document, rootMargin: "0px 0px -12% 0px"});
$$(".rv, .photo").forEach(el => seen.observe(el));
const loops = new IntersectionObserver(es => es.forEach(e => e.target.classList.toggle("off", !e.isIntersecting)));
[$(".hero"), $(".agents")].forEach(el => loops.observe(el));
const links = $$("nav a", nav), spy = new IntersectionObserver(es => es.forEach(e => {
  const a = links.find(l => l.hash === "#" + e.target.id);
  if (a) e.isIntersecting ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current");
}), {root: document, rootMargin: "-45% 0px -50% 0px"});
$$("#top, #problem, #about, #product, #how, #team").forEach(el => spy.observe(el));

/* ---------- scroll-linked: the problem connects, the laptop opens ---------- */
const problem = $(".problem"), reach = $(".reach"), device = $(".device");
let queued = false;
function onScroll() {
  queued = false;
  const vh = innerHeight; nav.classList.toggle("stuck", scrollY > 8);
  if (still.matches) { problem.style.setProperty("--p", 1); device.style.setProperty("--t", 0); return; }
  const mid = el => { const r = el.getBoundingClientRect(); return (r.top + r.height / 2) / vh; };   // 1 = centre at the fold, .5 = centred
  const p = clamp((1.02 - mid(reach)) / .5), t = clamp((mid(device) - .55) / .5);
  problem.style.setProperty("--p", (p * p * (3 - 2 * p)).toFixed(4));
  device.style.setProperty("--t", t.toFixed(4));
}
const queue = () => { if (!queued) { queued = true; requestAnimationFrame(onScroll); } };
addEventListener("scroll", queue, {passive: true}); addEventListener("resize", queue); still.addEventListener("change", queue); onScroll();

/* ---------- pointer parallax: eased, and the frame loop stops once it settles ---------- */
function follow(el, area, draw) {
  let tx = 0, ty = 0, x = 0, y = 0, raf = 0;
  const step = () => {
    x += (tx - x) * .07; y += (ty - y) * .07;
    if (Math.abs(tx - x) + Math.abs(ty - y) < .002) { x = tx; y = ty; raf = 0; } else raf = requestAnimationFrame(step);
    draw(x, y);
  };
  const go = (a, b) => { tx = a; ty = b; raf ||= requestAnimationFrame(step); };
  area.addEventListener("pointermove", e => {
    if (!hover.matches || still.matches) return;
    const r = area.getBoundingClientRect(); go((e.clientX - r.left) / r.width * 2 - 1, (e.clientY - r.top) / r.height * 2 - 1);
  });
  area.addEventListener("pointerleave", () => go(0, 0));
}
const vars = el => (x, y) => { el.style.setProperty("--mx", x.toFixed(4)); el.style.setProperty("--my", y.toFixed(4)); };
follow($(".stage"), $(".hero"), vars($(".stage")));
follow($(".net"), $(".agents .inner"), vars($(".net")));
follow(device, $(".product-top"), vars(device));

/* ---------- the glass: three lenses ray-marched in one fragment shader. The <img> underneath is the fallback. ---------- */
const VERT = "attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}";
const FRAG = `precision highp float;
uniform vec2 res; uniform vec2 rot;
mat3 ry(float a){float c=cos(a),s=sin(a);return mat3(c,0.,-s,0.,1.,0.,s,0.,c);}
mat3 rx(float a){float c=cos(a),s=sin(a);return mat3(1.,0.,0.,0.,c,s,0.,-s,c);}
// egg-shaped disc: radius r, half-thickness h, rounded edge e, axis z
float lens(vec3 p,float r,float h,float e){p.y*=.80+.07*p.y/r;p.x*=1.04;vec2 d=vec2(length(p.xy)-r+e,abs(p.z)-h+e);return (min(max(d.x,d.y),0.)+length(max(d,0.))-e)*.82;}
vec3 normal(vec3 p,float r,float h,float e){vec2 k=vec2(.002,0.);return normalize(vec3(lens(p+k.xyy,r,h,e)-lens(p-k.xyy,r,h,e),lens(p+k.yxy,r,h,e)-lens(p-k.yxy,r,h,e),lens(p+k.yyx,r,h,e)-lens(p-k.yyx,r,h,e)));}
// studio light: a soft window up left, a horizon and a warm bounce
vec3 env(vec3 d){float w=smoothstep(.55,.95,dot(d,normalize(vec3(-.5,.65,.6))));float s=smoothstep(.02,.0,abs(d.y-.15))*.25;return mix(vec3(.29,.46,.62),vec3(.86,.92,.95),smoothstep(-.5,.7,d.y))+w*vec3(.8)+s;}
vec4 shade(vec3 ro,vec3 rd,vec3 c,float r,float h,mat3 m,vec3 lo,vec3 hi,vec3 warm){
  ro=(ro-c)*m; rd=rd*m; float e=h*.55,t=2.,d=1.;
  for(int i=0;i<56;i++){d=lens(ro+rd*t,r,h,e);if(d<.001||t>7.)break;t+=d;}
  if(d>.004)return vec4(0.);
  vec3 p=ro+rd*t,n=normal(p,r,h,e),q=refract(rd,n,.68); float s=.03;
  for(int i=0;i<30;i++){float k=-lens(p+q*s,r,h,e);if(k<.001)break;s+=max(k,.004);}
  vec3 x=p+q*s,n2=normal(x,r,h,e);
  float f=pow(1.-max(dot(n,-rd),0.),3.),rim=smoothstep(.25,.95,length(p.xy*vec2(1.,.8))/r),edge=1.-abs(n.z);
  vec3 tint=mix(lo,hi,clamp(p.y/r*.5+.5+p.x/r*.18,0.,1.));
  tint=mix(tint,warm,smoothstep(-.35,.75,-p.x/r*.8+p.y/r*.35)*step(.5,warm.r));
  vec3 col=tint*(.84+.2*max(dot(n2,vec3(.4,-.5,-.6)),0.));
  col=mix(col,mix(tint,vec3(.74,.85,.91),.45),edge*.7);            // light gathers inside the edge
  col=mix(col,env(m*reflect(rd,n)),.08+.5*f);
  col+=vec3(1.)*pow(max(dot(reflect(rd,n),normalize(vec3(-.35,.7,.62)*m)),0.),70.)*.9;
  float a=clamp(.60+.16*rim+.35*edge+f*.4+s*.12,0.,.97);
  float aa=1.;return vec4(col*a*aa,a*aa);
}
vec4 scene(vec2 uv){
  vec3 rd=normalize(vec3(uv*.30,-1.)),ro=vec3(uv*.55,4.6);
  mat3 m=ry(-.86+rot.x)*rx(.10+rot.y);
  vec4 c=vec4(0.),s;
  s=shade(ro,rd,vec3(.34,.10,-.55),1.02,.17,m,vec3(.16,.42,.68),vec3(.55,.80,.96),vec3(0.));c=s;
  s=shade(ro,rd,vec3(-.06,-.10,.05),.76,.13,m,vec3(.29,.55,.78),vec3(.74,.88,.97),vec3(.93,.78,.58));c=s+c*(1.-s.a);
  s=shade(ro,rd,vec3(-.42,-.25,.62),.50,.10,m,vec3(.48,.70,.87),vec3(.88,.92,.93),vec3(.90,.71,.45));c=s+c*(1.-s.a);
  return c;
}
void main(){vec4 c=vec4(0.);for(int i=0;i<2;i++){vec2 o=vec2(i==0?-.25:.25,i==0?-.25:.25);c+=scene((gl_FragCoord.xy+o)/res*2.-1.);}gl_FragColor=c*.5;}`;
function glass() {
  const box = $(".glass"), cv = $("canvas", box), gl = cv.getContext("webgl", {alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: "low-power"});
  if (!gl) return;
  const prog = gl.createProgram();
  for (const [type, src] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]]) { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(prog, s); }
  gl.bindAttribLocation(prog, 0, "a"); gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return;                          // keep the still image
  gl.useProgram(prog); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  const uRes = gl.getUniformLocation(prog, "res"), uRot = gl.getUniformLocation(prog, "rot");
  let px = 0, py = 0, on = false, lost = false, last = 0;
  const draw = () => {
    if (lost) return;
    const n = Math.min(960, Math.round(cv.clientWidth * Math.min(devicePixelRatio, 1.5)));
    if (!n) return;
    if (cv.width !== n) cv.width = cv.height = n;
    gl.viewport(0, 0, n, n); gl.uniform2f(uRes, n, n);
    const sway = still.matches ? 0 : Math.sin(performance.now() / 2600) * .07;
    gl.uniform2f(uRot, px * .3 + sway, py * .16); gl.drawArrays(gl.TRIANGLES, 0, 3); box.classList.add("gl");
  };
  const loop = now => { if (!on) return; if (now - last > 32) { last = now; draw(); } if (!still.matches) requestAnimationFrame(loop); };
  new IntersectionObserver(([e]) => { if (e.isIntersecting && !on) { on = true; requestAnimationFrame(loop); } else if (!e.isIntersecting) on = false; }).observe(cv);
  cv.addEventListener("webglcontextlost", () => { lost = true; box.classList.remove("gl"); });
  addEventListener("resize", () => on && draw());
  follow(box, $(".final"), (x, y) => { px = x; py = y; });
}
glass();
