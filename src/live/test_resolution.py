"""Regression for the default eye render size, persistence, URL overrides and per-eye passes.
IWER emulates the compositor on a desktop canvas. Change only that synthetic output,
never force the app's 'high' desktop quality. Measurements are GL viewports.
"""

import base64
import json
from pathlib import Path
from browser import launch
from test_vr import SITE, device, sync_playwright

W = Path(__file__).resolve().parents[2] / "work/sharp"
W.mkdir(parents=True, exist_ok=True)
errors = []
report = {"site": SITE if SITE.startswith("http") else "varshavskaya.html", "physical_headset": False}
with sync_playwright() as p:
    b = launch(p)
    a = b.new_page(viewport={"width": 1330, "height": 750}, offline=SITE.startswith("file:"))
    a.set_default_timeout(90000)
    a.on("pageerror", lambda e: errors.append(str(e)[:300]))
    a.on("console", lambda m: errors.append(m.text[:300]) if m.type == "error" else None)
    a.add_init_script(device())

    def open_page(suffix="", reload=False):
        if reload:
            a.reload()
        else:
            a.goto(SITE + suffix + "#test")
        a.wait_for_function("window.streetTest && streetTest.frames>2 && streetTest.vr.available")

    def enter():
        a.locator("#vrBtn").click()
        a.locator("#enterXR").click()
        a.wait_for_function("streetTest.vr.frames>3 && !!streetTest.vr.session")

    def end():
        a.evaluate("streetTest.vr.finish()")
        a.wait_for_function(
            "(({vr,renderer:g})=>!vr.session && g.h<1200 && g.canvas.width===Math.max(g.w,g.present?g.present[0]:0))(streetTest)"
        )

    open_page()
    assert a.locator("#vrQuality").input_value() == "100"
    a.evaluate("""()=>{
        const {renderer:g,vr:v,hero:h,sky:s}=streetTest, gl=g.gl;
        h.jump(1);s.hold=true;s.t=2;s.snow=0;
        const draw=v.draw.bind(v),rend=g.render.bind(g),land=g.ground.bind(g);
        let tick=0;
        window.result={frames:0,scene:[],present:[],mismatch:[],calls:0};
        v.draw=(t,f)=>{
          if(!tick){g.canvas.width=4000;g.canvas.height=2040}
          draw(1000+tick*34,f);tick++;
        };
        g.ground=()=>{
          if(v.session){
            const rect=Array.from(gl.getParameter(gl.VIEWPORT));
            if(result.scene.length<2)result.scene.push(rect);
            if(rect[2]!==2000||rect[3]!==2040)result.mismatch.push([v.frames,'internal',rect]);
            result.calls++;
          }
          land();
        };
        g.render=(h,s,o)=>{
          rend(h,s,o);
          if(!o?.proj)return;
          const rect=Array.from(gl.getParameter(gl.VIEWPORT));
          if(result.present.length<2)result.present.push(rect);
          if(rect[2]!==2000||rect[3]!==2040)result.mismatch.push([v.frames,'output',rect]);
          if(o.viewport.x===0)return;
          result.frames++;
          if(v.frames===427)window.evidence=g.canvas.toDataURL("image/png");
        };
    }""")
    enter()
    a.wait_for_function("result.frames>=432", timeout=180000)
    result = a.evaluate("""()=>{const {renderer:g,vr:v}=streetTest;
       return {...result,gl:g.gl.getError(),size:v.resolution,monitor:document.querySelector('#quality').value}}""")
    print(
        "Default",
        result["frames"],
        result["scene"],
        result["present"],
        len(result["mismatch"]),
        flush=True,
    )
    assert result["gl"] == 0 and result["monitor"] == "auto" and not result["mismatch"]
    assert result["calls"] == 2 * result["frames"] and result["present"] == [
        [0, 0, 2000, 2040],
        [2000, 0, 2000, 2040],
    ]
    report["stressed"] = result
    end()
    png = base64.b64decode(a.evaluate("window.evidence.split(',')[1]"))
    assert len(png) > 300000
    (W / ("public-427.png" if SITE.startswith("http") else "local-427.png")).write_bytes(png)
    # Change both settings deliberately in opposite directions. The user can
    # choose a cheaper monitor preview without sacrificing VR quality.
    a.locator("#vrBtn").click()
    a.locator("#vrQuality").select_option("125")
    open_page(reload=True)
    assert a.locator("#vrQuality").input_value() == "125"
    a.locator("#helpBtn").click()
    a.locator("#quality").select_option("low")
    a.locator("#help [data-close]").click()
    enter()
    a.evaluate("""()=>{const g=streetTest.renderer;g.canvas.width=4000;g.canvas.height=2040}""")
    a.wait_for_function("streetTest.renderer.w===2500 && streetTest.renderer.h===2550", timeout=14000)
    report["persisted"] = a.evaluate("streetTest.vr.resolution")
    assert a.locator("#quality").input_value() == "low"
    end()
    for expected in [100, 125, 80]:
        open_page("?vr=" + str(expected))
        assert a.locator("#vrQuality").input_value() == str(expected)
        enter()
        a.evaluate("""()=>{const g=streetTest.renderer;g.canvas.width=4000;g.canvas.height=2040}""")
        a.wait_for_function("streetTest.vr.resolution?.output==='2000 × 2040'")
        size = a.evaluate("streetTest.vr.resolution")
        assert size["render"] == [20 * expected, round(20.4 * expected)]
        report["vr=" + str(expected)] = size
        print("Link", expected, size["render"], flush=True)
        end()
    assert not errors, errors
    report["errors"] = errors
    b.close()
(W / ("public-resolution.json" if SITE.startswith("http") else "local-resolution.json")).write_text(
    json.dumps(report, ensure_ascii=False, indent=2)
)
