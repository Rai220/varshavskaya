"""Generate a cover from the real runtime at the Christmas tree."""

from pathlib import Path
from playwright.sync_api import sync_playwright
from browser import launch

root = Path(__file__).resolve().parents[2]
with sync_playwright() as p:
    b = launch(p)
    a = b.new_page(viewport={"width": 1920, "height": 1080}, offline=True)
    a.goto((root / "work/live/walk.html").as_uri() + "#test")
    a.wait_for_function("window.streetTest&&streetTest.frames>3")
    a.evaluate("""()=>{
      const {hero:h,sky:s,renderer:g}=streetTest;
      if (!g.gl)throw Error('GPU required');
      // SberKot greets the viewer at the tree, mid-wave.
      const c=streetTest.cat;
      if(c){c.stay();c.teleport(1.95,-5.6,Math.atan2(h.x-1.95,h.y+5.6));c.gesture('wave');for(let i=0;i<54;i++)c.update(1/60,h,s)}
      s.t=2.70;s.hold=true;s.fx=1.8;s.fy=-.7;s.snow=1.72;
      h.x=.76;h.y=-9.52;h.pitch=.087;h.yaw=-.017;h.fov=1.025;
      document.querySelectorAll('#street > *:not(#world)').forEach(o=>o.hidden=true);
    }""")
    a.wait_for_timeout(400)
    a.screenshot(path=root / "views/avenue.jpg", type="jpeg", quality=90)
    b.close()
