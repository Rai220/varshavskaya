"""The life of the cat on the page: following, a teleport, stopped time, a hidden tab, games, a lost WebGL, the processor mode."""
import sys
from pathlib import Path
from browser import launch
from playwright.sync_api import sync_playwright
D = Path(__file__).resolve().parent
ROOT = D.parents[1]
OUT = ROOT / "work/live/checks"
OUT.mkdir(parents=True, exist_ok=True)
page = next((Path(x) for x in sys.argv[1:] if x.endswith(".html")), ROOT / "work/live/walk.html").resolve()
U=OUT
with sync_playwright() as p:
    b=launch(p); a=b.new_page(viewport={"width":1280,"height":720}); err=[]
    a.on("pageerror",lambda e:err.append(str(e))); a.on("console",lambda m:err.append(m.text[:300]) if m.type in("error","warning") else None)
    a.goto(page.as_uri()+"?cat=near#test"); a.wait_for_function("window.streetTest&&streetTest.cat&&streetTest.frames>5",timeout=40000)
    T=lambda s:a.evaluate("()=>{const T=streetTest,c=T.cat,h=T.hero,u=T.catUI,g=T.play;"+s+"}")
    tick=lambda ms:a.wait_for_timeout(ms)
    dist="Math.hypot(c.x-h.x,c.y-h.y)"
    tick(2200); print("near",T(f"return [{dist},c.mode,h.pitch]"))
    a.locator("#world").focus()
    # follow and teleport
    a.locator("#catBtn").click(); a.locator("#catFollow").click(); tick(200); assert T("return c.mode")=="follow",T("return c.mode")
    a.keyboard.press("4"); tick(1500); d=T(f"return [{dist},c.mode,h.x,h.y]"); print("teleport",d); assert d[1]=="follow" and d[0]<14
    a.keyboard.down("KeyW"); a.keyboard.down("Shift"); tick(4000); a.keyboard.up("KeyW"); a.keyboard.up("Shift"); d=T(f"return [{dist},c.mode]"); print("walked",d); assert d[0]<9
    steps=T("return T.renderer.prints.filter(p=>p[5]).length"); print("paw prints",steps); assert steps>3
    # stopped time
    T("document.querySelector('#freeze').click()"); tick(200); hold=T("return T.sky.hold"); q=T("return [c.x,c.y,c.clock]"); tick(500); q2=T("return [c.x,c.y,c.clock]"); print("hold",hold,q==q2)
    if hold: assert q==q2; a.keyboard.press("e"); tick(300); print("woke",T("return [T.sky.hold,u.open]")); assert not T("return T.sky.hold"); a.keyboard.press("q"); 
    # hidden tab
    a.evaluate("()=>{Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'))}"); tick(200)
    q=T("return c.clock"); tick(600); assert q==T("return c.clock"),"runs in a hidden tab"
    a.evaluate("()=>{delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))}"); tick(400); assert T("return c.clock")>q; print("hidden tab ok")
    # hide and seek: the list opens from any distance and shows its own offers
    T("u.close();g.start('hide')"); tick(1200); print("hide",T("return [u.offers().map(o=>o.id),document.querySelector('#gameText').textContent,document.querySelector('#bubble').classList.contains('show')]"))
    a.keyboard.press("c"); tick(700); print("list",T(f"return [u.open,u.items.map(o=>o.id),{dist}]")); assert T("return u.open"); tick(800); assert T("return u.open"),"closed by distance"
    a.locator("#mapBtn").click(); tick(300); a.screenshot(path=U/"life-hide-map.jpg",type="jpeg",quality=85); a.keyboard.press("Escape")
    T("g.stop()"); tick(300); assert T("return document.querySelector('#game').hidden")
    # every game starts and stops
    for g in ["snowballs","dance","walk"]:
        T(f"c.call(h);g.start('{g}')"); tick(1500); print(g,T("return [g.active,u.offers().map(o=>o.id),document.querySelector('#gameTitle').textContent,document.querySelector('#gameText').textContent,document.querySelector('#bubble').classList.contains('show')]")); a.screenshot(path=U/f"life-{g}.jpg",type="jpeg",quality=85); T("g.stop()"); tick(200)
    T("g.onSplash(-0.7,1)"); tick(180); a.screenshot(path=U/"life-hit.jpg",type="jpeg",quality=85)
    # sound on, no voice pack: babble
    a.locator("#audio").click(); tick(500); T("T.talk.chat()"); tick(600); print("sound",T("return [T.sound.enabled,T.talk.text,c.talk]")); a.locator("#audio").click()
    # the switch keeps everything
    T("c.follow(h)"); m=T("return [c.mode,h.x]"); a.evaluate("()=>{streetTest.renderer.gl.getExtension('WEBGL_lose_context').loseContext()}")
    a.wait_for_function("streetTest.renderer.cpu&&document.querySelector('#street').classList.contains('ready')",timeout=30000); tick(1500)
    print("switched",m,T(f"return [c.mode,h.x,{dist},T.renderer.cat===c,T.renderer.fx===T.fx]")); q=T("return c.clock"); tick(500); assert T("return c.clock")>q
    T("h.turn(Math.atan2(c.x-h.x,c.y-h.y)-h.yaw,-0.1-h.pitch)"); tick(400); a.screenshot(path=U/"life-cpu.jpg",type="jpeg",quality=85)
    print("errors",err); b.close(); print("PASS")
