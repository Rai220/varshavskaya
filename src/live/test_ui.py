"""SberKot UI: keyboard, mouse, touch, persistence, overlaps at several sizes. test_ui.py [page.html] [cpu]"""
import sys, math
from pathlib import Path
from browser import launch
from playwright.sync_api import sync_playwright
D = Path(__file__).resolve().parent
ROOT = D.parents[1]
OUT = ROOT / "work/live/checks"
OUT.mkdir(parents=True, exist_ok=True)
page = next((Path(x) for x in sys.argv[1:] if x.endswith(".html")), ROOT / "work/live/walk.html").resolve()
page=page.as_uri(); cpu="cpu" in sys.argv; W=OUT
Q="?cat=near"+("&mode=cpu" if cpu else "")+"#test"
OVER="""()=>{const ids=['.brand','header nav','#keys','#local','#auto','#hint-touch','#stick','#prompt','#choices','#game','#bubble','.panel:not([hidden])','#notice.show'];
const v=ids.flatMap(s=>[...document.querySelectorAll(s)].map(e=>[s,e])).filter(([s,e])=>{let o=1;for(let n=e;n&&n.nodeType===1;n=n.parentElement){const c=getComputedStyle(n);if(c.display==='none'||c.visibility==='hidden')return false;o*=+c.opacity}return o>.05&&e.getBoundingClientRect().width>1});
const out=[];for(let i=0;i<v.length;i++){const a=v[i][1].getBoundingClientRect();if(a.left<-1||a.top<-1||a.right>innerWidth+1||a.bottom>innerHeight+1)out.push(v[i][0]+' leaves the page '+[a.left,a.top,a.right,a.bottom].map(Math.round));
for(let j=i+1;j<v.length;j++){const b=v[j][1].getBoundingClientRect(),w=Math.min(a.right,b.right)-Math.max(a.left,b.left),h=Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top);if(w>1&&h>1&&!(v[i][0].includes('panel')||v[j][0].includes('panel')))out.push(v[i][0]+' x '+v[j][0]+' '+Math.round(w)+'x'+Math.round(h))}}return out}"""
with sync_playwright() as p:
    b=launch(p,webgl=not cpu); errs=[]
    def open_(w,h,touch):
        c=b.new_context(viewport={"width":w,"height":h},has_touch=touch,is_mobile=touch,device_scale_factor=1); a=c.new_page()
        a.on("pageerror",lambda e:errs.append(str(e)[:300])); a.on("console",lambda m:errs.append(m.text[:300]) if m.type in("error","warning") else None)
        a.goto(page+Q); a.wait_for_function("window.streetTest&&streetTest.frames>3&&streetTest.catUI.present",timeout=40000); a.wait_for_timeout(500); return c,a
    J=lambda a,c:a.evaluate("()=>{const {hero:h,looking:l,cat,play,talk,catUI:u,renderer:g,level}=streetTest;"+c+"}")
    onscreen="const e=g.eye,b=g.basis,q=cat.head.map((v,i)=>v-e[i]),d=i=>q[0]*b[i]+q[1]*b[i+1]+q[2]*b[i+2];return [(.5+.5*d(0)*g.lx/d(6))*innerWidth,(.5-.5*d(3)*g.ly/d(6))*innerHeight]"
    # desktop, mouse not captured
    c,a=open_(1280,720,False); tick=a.wait_for_timeout
    assert a.locator("#prompt").is_visible(); a.keyboard.press("e"); tick(900); assert J(a,"return u.open") and a.locator("#choices").is_visible() and a.locator("#bubble").is_visible()
    print("catSays:",a.locator("#catSays").text_content()); n=J(a,"return u.items.length"); assert 2<=n<=6
    y=J(a,"return [h.x,h.y]"); a.keyboard.down("s"); tick(350); a.keyboard.up("s"); assert math.dist(y,J(a,"return [h.x,h.y]"))>.15 and J(a,"return u.open"),"WASD while the list is open"
    ids=J(a,"return u.items.map(o=>o.id)"); print(ids); k=ids.index("snowballs"); a.keyboard.press(str(k+1)); tick(400); assert J(a,"return play.active")=="snowballs" and not J(a,"return u.open"); assert a.locator("#game").is_visible(); print("game:",a.locator("#game").inner_text().replace("\n"," | "))
    a.keyboard.press("q"); tick(200); assert not J(a,"return play.active"); assert not a.locator("#game").is_visible()
    a.keyboard.press("3"); tick(200); assert abs(J(a,"return h.y")-2.18)<.1; a.keyboard.press("r"); tick(200); assert abs(J(a,"return h.y")+10.1)<.05
    # click on the cat opens the list instead of capturing the mouse
    J(a,"u.close();cat.teleport(h.x+.6,h.y+2.4,Math.PI);cat.stay();return 0"); tick(300); q=J(a,onscreen); a.mouse.click(*q); tick(300); assert J(a,"return u.open&&!l.locked"),q
    a.locator("#choiceList button").nth(0).click(); tick(150); print("chat:",J(a,"return talk.text"))
    J(a,"cat.teleport(h.x+.3,h.y+8.5,0);cat.stay();return 0"); tick(900); assert not J(a,"return u.open"),"closes when far"
    J(a,"cat.stroll();return 0"); a.keyboard.press("c"); tick(200); assert J(a,"return cat.mode") in("call","near")
    a.keyboard.press("m"); tick(150); a.screenshot(path=W/"ui-map.jpg",type="jpeg"); a.keyboard.press("Escape")
    # panel and persistence
    a.locator("#catBtn").click(); tick(150); print("status:",a.locator(".friend").inner_text().replace("\n"," | ")); a.locator("#catFollow").click(); tick(150); assert J(a,"return cat.mode")=="follow"
    a.locator("#catBtn").click(); assert a.locator("#catFollow").inner_text()=="Отпустить"; a.locator("#catShown").uncheck(); tick(300); assert not J(a,"return cat.enabled"); a.locator("#catVoice").uncheck()
    print(a.evaluate("localStorage.getItem('varshavskaya.sberkot.ui.v1')")); a.goto(page+Q.replace("?cat=near&","?").replace("?cat=near","")); a.reload(); a.wait_for_function("window.streetTest&&streetTest.catUI.present"); tick(300); assert J(a,"return !cat.enabled&&talk.voice==='off'"); a.keyboard.press("c"); tick(150); assert J(a,"return cat.enabled")
    J(a,"u.splash();return 0"); tick(80); a.screenshot(path=W/"ui-hit.jpg",type="jpeg"); c.close()
    # overlaps
    for w,h,t in [(1280,720,0),(1920,1080,0),(1024,768,0),(844,390,1),(390,844,1),(360,640,1),(700,1000,1)]:
        c,a=open_(w,h,bool(t)); tick=a.wait_for_timeout; bad={}
        def chk(tag):
            o=a.evaluate(OVER); 
            if o: bad[tag]=o
        chk("plain")
        if t: a.touchscreen.tap(*J(a,onscreen)); 
        else: J(a,"u.talk();return 0")
        tick(1300); assert J(a,"return u.open"),"tap on the cat"; chk("talk")
        i=J(a,"return u.items.findIndex(o=>o.id==='snowballs')"); el=a.locator("#choiceList button").nth(i); el.tap() if t else el.click(); tick(500); chk("game"); assert J(a,"return play.active")=="snowballs"
        if t:
            J(a,"window.n=0;const f=play.throwBall.bind(play);play.throwBall=(...q)=>{n++;return f(...q)};return 0"); a.touchscreen.tap(w*.5,h*.45); tick(150); assert a.evaluate("n")==1,"tap throws"
        J(a,"play.stop();talk.say({text:'Кто-то забыл варежку на скамейке. Я положу её повыше, вдруг хозяин вернётся!'},{force:true});return 0"); tick(300); chk("line")
        J(a,"h.turn(2.6,0);return 0"); tick(200); chk("away"); a.screenshot(path=W/f"ui-away-{w}.jpg",type="jpeg")
        print(w,h,bad or "clean"); c.close()
    print("errors",errs); assert not errs; b.close(); print("PASS")
