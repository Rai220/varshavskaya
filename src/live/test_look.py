"""Mouse look through a stubbed Pointer Lock: Headless Shell refuses the real one."""
import sys, math, json
from pathlib import Path
from browser import launch
from playwright.sync_api import sync_playwright
D = Path(__file__).resolve().parent
ROOT = D.parents[1]
OUT = ROOT / "work/live/checks"
OUT.mkdir(parents=True, exist_ok=True)
page = next((Path(x) for x in sys.argv[1:] if x.endswith(".html")), ROOT / "work/live/walk.html").resolve()
CAT = "class StreetCat " in page.read_text()  # the companion is optional
READY = "window.streetTest&&streetTest.frames>5" + ("&&streetTest.catUI.present" if CAT else "")
page=page.as_uri()
STUB="""(()=>{let el=null;window.lockMode='ok';window.asked=[];
Object.defineProperty(document,'pointerLockElement',{get:()=>el,configurable:true});
const change=()=>document.dispatchEvent(new Event('pointerlockchange'));
HTMLCanvasElement.prototype.requestPointerLock=function(o){asked.push([lockMode,!!o?.unadjustedMovement]);const c=this;
 if(lockMode==='noraw'&&o?.unadjustedMovement)return Promise.reject(new DOMException('raw','NotSupportedError'));
 if(lockMode==='deny'){return Promise.reject(new DOMException('no','NotAllowedError'))}
 if(lockMode==='cool'){lockMode='ok';return Promise.reject(new DOMException('exited','SecurityError'))}
 if(lockMode==='mute')return undefined;
 return new Promise(r=>setTimeout(()=>{el=c;change();r()},15))};
document.exitPointerLock=()=>{if(el){el=null;setTimeout(change,0)}};
window.esc=()=>{el=null;change()};
window.mm=(x,y)=>document.dispatchEvent(new MouseEvent('mousemove',{movementX:x,movementY:y,bubbles:true}));})()"""
with sync_playwright() as p:
    b=launch(p); a=b.new_page(viewport={"width":1280,"height":720}); errs=[]
    a.on("pageerror",lambda e:errs.append(str(e))); a.on("console",lambda m:errs.append(m.text) if m.type in("error","warning") else None)
    a.add_init_script(STUB); a.goto(page+"?cat=near#test"); a.wait_for_function(READY)
    js=lambda c:a.evaluate("()=>{const {hero:h,looking:l,cat,play,catUI:u}=streetTest;"+c+"}")
    at=lambda:js("return [h.x,h.y,h.yaw,h.pitch]"); tick=a.wait_for_timeout
    locked=lambda v:a.wait_for_function("v=>streetTest.looking.locked===v&&document.querySelector('#street').classList.contains('locked')===v",arg=v,timeout=5000)
    # capture without a jump
    a.keyboard.down("w"); tick(200); y0=at(); a.mouse.click(300,560); 
    js("return 0"); locked(True); s=at(); js("mm(420,-300);return 0"); assert abs(at()[2]-s[2])<1e-9,"recentre event passed"
    tick(140); before=at(); assert before[1]>y0[1]+.1,"walking stopped on capture"; a.keyboard.up("w"); tick(400)
    s=at(); js("for(let i=0;i<10;i++)mm(12,-5);return 0"); e=at(); gain=(e[2]-s[2])/120; print("gain",gain,"pitch",(e[3]-s[3])/50); assert abs(gain-.00224)<1e-6 and e[3]>s[3]
    # spike, then a flick
    s=at(); js("mm(8,0);mm(900,40);mm(9,0);return 0"); assert abs(at()[2]-s[2]-17*.00224)<1e-6,"spike passed"
    s=at(); js("mm(260,0);mm(270,0);return 0"); assert abs(at()[2]-s[2]-530*.00224)<1e-6,"flick lost"
    # zoom scales the gain
    a.mouse.wheel(0,-400); tick(500); z=js("return [h.zoom,Math.tan(h.fov/2)/Math.tan(h.fov/h.zoom/2)]"); s=at(); js("mm(100,0);return 0"); assert z[0]<.9 and abs(at()[2]-s[2]-.224*z[1])<1e-6,z
    a.mouse.wheel(0,2000); tick(300)
    # captured click throws, right button frees
    n=js("return play?.balls||0"); a.mouse.down(); tick(60); a.mouse.up(); js("return 0"); thrown=js("return (play?.balls||0)"); print("balls",n,thrown,js("return document.querySelector('#dot').className"))
    a.mouse.down(button="right"); a.mouse.up(button="right"); locked(False)
    s=at(); js("mm(50,50);return 0"); assert at()==s or math.dist(at(),s)<1e-3
    # L toggles
    a.keyboard.press("l"); locked(True); a.keyboard.press("l"); locked(False)
    # a panel frees the cursor
    a.keyboard.press("l"); locked(True); a.keyboard.press("m"); locked(False); assert a.locator("#map").is_visible(); a.keyboard.press("Escape")
    # quick click after Esc: retried after the pause of the browser
    a.mouse.click(300,560); locked(True); js("esc();lockMode='cool';return 0"); locked(False); a.mouse.click(300,560); locked(True); print("cooldown retry ok")
    # raw input missing
    a.keyboard.press("l"); locked(False); js("lockMode='noraw';asked.length=0;return 0"); tick(1400); a.mouse.click(300,560); locked(True); print("raw fallback",js("return asked"))
    a.keyboard.press("l"); locked(False)
    # keys: E and Q no longer turn, arrows do
    js("u.close();if(cat)cat.enabled=false;return 0"); s=at(); a.keyboard.down("e"); tick(250); a.keyboard.up("e"); a.keyboard.down("q"); tick(250); a.keyboard.up("q"); assert abs(at()[2]-s[2])<1e-6
    a.keyboard.down("ArrowRight"); tick(300); a.keyboard.up("ArrowRight"); assert at()[2]>s[2]+.2; js("if(cat)cat.enabled=true;return 0")
    # settings persist
    a.locator("#helpBtn").click(); a.locator("#mouseGain").evaluate("e=>{e.value=50;e.dispatchEvent(new Event('input',{bubbles:true}))}"); a.locator("#invertY").check(); a.reload(); a.wait_for_function(READY)
    assert js("return [l.sensitivity,l.invert]")==[50,True]; a.mouse.click(300,560); locked(True); tick(120); s=at(); js("mm(100,20);return 0"); e=at(); assert abs(e[2]-s[2]-.112)<1e-6 and abs(e[3]-s[3]-.0224)<1e-6
    a.keyboard.press("l"); locked(False)
    # capture switched off: drag to look, click to walk
    a.locator("#helpBtn").click(); a.locator("#autoLock").uncheck(); a.keyboard.press("Escape")
    s=at(); a.mouse.move(640,360); a.mouse.down(); a.mouse.move(520,360,steps=6); a.mouse.up(); assert at()[2]>s[2]+.05 and not js("return l.locked")
    js("if(cat)cat.enabled=false;h.jump(1);return 0"); tick(100); a.mouse.click(420,640); tick(300); assert js("return h.path.length>0||h.distance>0.1"); a.keyboard.press("Space")
    a.locator("#helpBtn").click(); a.locator("#autoLock").check(); a.keyboard.press("Escape")
    # refusal: a hint and drag, L repeats
    js("lockMode='deny';return 0"); tick(1500); s=at(); a.mouse.move(640,360); a.mouse.down(); tick(60); a.mouse.move(500,360,steps=6); a.mouse.up(); assert js("return l.denied"); assert at()[2]>s[2]+.05,"first drag after refusal"
    print("hint:",a.locator("#notice").inner_text()); s=at(); a.mouse.move(640,360); a.mouse.down(); a.mouse.move(740,360,steps=6); a.mouse.up(); assert at()[2]<s[2]-.05
    js("lockMode='ok';return 0"); a.keyboard.press("l"); locked(True); a.keyboard.press("l"); locked(False)
    # neither granted nor refused
    js("lockMode='mute';return 0"); a.mouse.click(300,560); tick(3200); assert js("return l.denied&&!l.waiting")
    # blur
    js("lockMode='ok';return 0"); a.keyboard.press("l"); locked(True); js("window.dispatchEvent(new Event('blur'));return 0"); locked(False)
    print("errors",errs); assert not errs; b.close(); print("PASS")
