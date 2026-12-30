"""SberKot in a simulated headset: the ray menu, a game, a throw and petting."""
import sys, math, re, json
from pathlib import Path
from browser import launch
from playwright.sync_api import sync_playwright
D = Path(__file__).resolve().parent
ROOT = D.parents[1]
OUT = ROOT / "work/live/checks"
OUT.mkdir(parents=True, exist_ok=True)
page = next((Path(x) for x in sys.argv[1:] if x.endswith(".html")), ROOT / "work/live/walk.html").resolve()
page=page.as_uri(); W=OUT; tag="vr"; L=D
from test_vr import IWER
code,names=IWER.read_text().rsplit("export{",1)
pick=lambda n:re.search(r"([\w$]+) as "+n+r"[,}]",names)[1]
dev="(()=>{"+code+";"+(Path(L)/"sense_device.js").read_text()+f""";installSenseTest({pick("XRDevice")},{pick("generic")});}})()"""
with sync_playwright() as p:
    b=launch(p); a=b.new_page(viewport={"width":1350,"height":736}); errs=[]
    a.on("pageerror",lambda e:errs.append(str(e)[:400])); a.on("console",lambda m:errs.append(m.text[:600]) if m.type in("error","warning") else None)
    a.add_init_script(dev); a.goto(page+"?cat=near#test"); a.wait_for_function("window.streetTest&&streetTest.frames>5&&streetTest.catUI.present")
    js=lambda c:a.evaluate("()=>{const {hero:h,renderer:g,vr:v,cat,play,talk,catUI:u,level:l}=streetTest,c=window.device?.controllers;"+c+"}")
    tick=a.wait_for_timeout
    a.locator("#vrBtn").click(); a.wait_for_function("streetTest.vr.available"); a.screenshot(path=W/f"{tag}-panel.jpg",type="jpeg"); a.locator("#enterXR").click(); a.wait_for_function("streetTest.vr.frames>=10")
    assert not errs,errs
    # Park the cat straight ahead and aim the right hand at him.
    js("cat.stay&&cat.stay();const s=Math.sin(h.yaw),k=Math.cos(h.yaw);cat.x=h.x+2*s;cat.y=h.y+2*k;return 0"); tick(200)
    aim="""const t=[cat.head[0],cat.head[1],cat.head[2]-.1];const R=c.right,q=R.position;"""
    def point_at(dz=-.1,dx=0):
        # Solve the controller orientation from the world direction through the app's own axes.
        js(f"""const o=[.2,1.25,-.25];c.right.position.set(...o);const w=v.point([1,0,0,0,0,1,0,0,0,0,1,0,o[0],o[1],o[2],1]);
        const d=[cat.head[0]+({dx})*Math.cos(h.yaw)-w[0],cat.head[1]-({dx})*Math.sin(h.yaw)-w[1],cat.head[2]+({dz})-w[2]],n=Math.hypot(...d);
        const lx=v.cs*d[0]-v.sn*d[1],lz=-(v.sn*d[0]+v.cs*d[1]),ly=d[2];const pitch=Math.asin(ly/n),yaw=Math.atan2(-lx,-lz);
        const cy=Math.cos(yaw/2),sy=Math.sin(yaw/2),cp=Math.cos(pitch/2),sp=Math.sin(pitch/2);c.right.quaternion.set(cy*sp,sy*cp,-sy*sp,cy*cp);return 0""")
    point_at(); tick(150); js("c.right.updateButtonValue('trigger',1);return 0"); tick(250)
    ray=js("return v.rays[0]"); print("ray",ray); assert ray and ray["pick"]
    pos=js("return [h.x,h.y]"); js("c.right.updateButtonValue('trigger',0);return 0"); tick(400)
    assert js("return u.open") and math.dist(pos,js("return [h.x,h.y]"))<.02; print("line:",js("return talk.text"))
    a.screenshot(path=W/f"{tag}-talk.jpg",type="jpeg",quality=90)
    # Choose a reply with the ray: aim at row 2.
    js("window.R=v.replies;return 0")
    d=js("const r=v.replies,i=2,y=r.centre[2]+(.5-(14+(i+.5)*100)/r.used)*r.span[1];const s=Math.sin(h.yaw),k=Math.cos(h.yaw);return [(r.centre[0]-cat.head[0])*k-(r.centre[1]-cat.head[1])*s, y-cat.head[2], u.items.map(o=>o.id)]"); print("row",d)
    point_at(d[1],d[0]); tick(250); assert js("return u.chosen")==2,js("return [u.chosen,v.rays]"); a.screenshot(path=W/f"{tag}-row.jpg",type="jpeg",quality=90)
    js("c.right.updateButtonValue('trigger',1);return 0"); tick(120); js("c.right.updateButtonValue('trigger',0);return 0"); tick(300)
    print("active",js("return [play.active,u.open]")); assert js("return !u.open")
    tick(200); a.screenshot(path=W/f"{tag}-game.jpg",type="jpeg",quality=90)
    js("play.stop();return 0")
    # Snowball: form, look, throw forward and up.
    js("window.throws=[];const t=play.throwBall.bind(play);play.throwBall=(...q)=>{throws.push(q);return t(...q)};c.right.position.set(.15,1.35,-.45);c.right.updateButtonValue('squeeze',1);return 0"); tick(250)
    assert js("return [...v.hands.values()].some(x=>x.ball)"); a.screenshot(path=W/f"{tag}-ball.jpg",type="jpeg",quality=90)
    a.evaluate("""()=>new Promise(done=>{const c=device.controllers,t0=performance.now();const f=()=>{const t=(performance.now()-t0)/1000;c.right.position.set(.15,1.35+1.2*t,-.45-4*t);if(t<.12)requestAnimationFrame(f);else{c.right.updateButtonValue('squeeze',0);done()}};f()})"""); tick(200)
    th=js("return throws"); print("throw",th); assert len(th)==1
    # left squeeze: call / release
    js("cat.stroll();return 0"); m0=js("return cat.mode"); js("c.left.updateButtonValue('squeeze',1);return 0"); tick(200); js("c.left.updateButtonValue('squeeze',0);return 0"); m1=js("return cat.mode"); js("u.close();return 0"); tick(150)
    js("c.left.updateButtonValue('squeeze',1);return 0"); tick(200); js("c.left.updateButtonValue('squeeze',0);return 0"); tick(100); print("modes",m0,m1,js("return cat.mode"))
    assert m1 in("call","near") and js("return cat.mode")=="stroll"
    # pet: the hand at his head
    js("cat.stay();window.pets=0;const q=play.pet.bind(play);play.pet=()=>{pets++;return q()};const s=Math.sin(h.yaw),k=Math.cos(h.yaw);cat.x=h.x+.8*s;cat.y=h.y+.8*k;return 0"); tick(150)
    js("const d=[cat.head[0]-h.x,cat.head[1]-h.y];c.right.position.set(v.previous[0]+v.cs*d[0]-v.sn*d[1],cat.head[2]-h.ground+.12,v.previous[1]-(v.sn*d[0]+v.cs*d[1]));return 0"); tick(1100); print("pets",js("return pets")); assert js("return pets")==1
    js("return v.finish()"); tick(400); assert js("return !v.session&&!g.gl.getError()"); print("errors",errs); assert not errs; b.close(); print("PASS")
