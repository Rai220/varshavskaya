"""Headless installed Chrome. UI, motion, loss of context, weather and real touch events."""

from pathlib import Path
from playwright.sync_api import sync_playwright
from browser import launch
import sys, time, json, io
from PIL import Image
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
W = ROOT / "work/live"
W.mkdir(parents=True, exist_ok=True)
page_file = ROOT / "varshavskaya.html" if "final" in sys.argv else W / "walk.html"


def test(p, mode):
    cpu = "cpu" in mode
    touch = "touch" in mode
    desktop = not touch
    b = launch(p, webgl=not cpu, args=["--autoplay-policy=no-user-gesture-required"])
    w, h = (390, 844) if touch else (1280, 800)
    ctx = b.new_context(viewport={"width": w, "height": h}, offline=True, has_touch=touch)
    a = ctx.new_page()
    a.set_default_timeout(15000)
    req = []
    errors = []
    a.on("pageerror", lambda e: errors.append(str(e)))
    a.on("request", lambda r: req.append(r.url[:60]) if r.url.startswith(("http:", "https:")) else None)
    a.on("console", lambda m: print("ERROR", m.text[:480], flush=True) if m.type == "error" else None)
    a.add_init_script("""window.gls=[];const nativeCtx=HTMLCanvasElement.prototype.getContext;
 HTMLCanvasElement.prototype.getContext=function(n,...args){
  let c=nativeCtx.call(this,n,...args);if(n==='webgl2'||n==='webgl')window.gls.push([n,!!c]);return c};""")

    def js(code):
        return a.evaluate(
            "()=>{const {hero:h,renderer:g,sky:s,level:l,sound:snd}=streetTest;" + code + "}"
        )

    def state():
        return js(
            "return [h.x,h.y,h.z,h.yaw,h.pitch,h.distance,streetTest.frames,h.path.length,!!h.auto,streetTest.fps,!!g.cpu]"
        )

    def snap(tag):
        a.wait_for_timeout(130)
        img = a.screenshot(path=W / f"qa-{mode}-{tag}.jpg", type="jpeg", quality=92)
        arr = np.asarray(Image.open(io.BytesIO(img)))
        assert arr.std() > 13 and arr[100:-80].std() > 16
        return arr.astype(float)

    start = time.perf_counter()
    a.goto(page_file.as_uri() + "#test")
    a.wait_for_function("window.streetTest&&streetTest.frames>5")
    result = dict(
        version=b.version,
        seconds=round(time.perf_counter() - start, 3),
        size=[w, h],
        contexts=a.evaluate("gls"),
    )
    print("start", mode, result, flush=True)
    if cpu:
        assert result["contexts"][0] == ["webgl2", False]
    assert state()[-1] == cpu
    a.wait_for_timeout(540)
    img1 = snap("start")
    f = state()[6]
    a.wait_for_timeout(860)
    img2 = snap("weather")
    delta = abs(img2 - img1).mean(axis=2)
    result["motion_pixels"] = float(np.mean(delta > 10).round(4))
    assert result["motion_pixels"] > 0.001
    print("motion", result["motion_pixels"], flush=True)
    if touch:
        cd = ctx.new_cdp_session(a)

        def finger(i, x, y):
            return dict(id=i, x=x, y=y, radiusX=3, radiusY=3, force=1)

        def event(kind, points):
            cd.send("Input.dispatchTouchEvent", dict(type=kind, touchPoints=points))

        r = a.locator("#stick").bounding_box()
        x = r["x"] + r["width"] / 2
        y = r["y"] + r["height"] / 2
        L = finger(0, x, y)
        event("touchStart", [L])
        held = finger(0, x, y - 36)
        event("touchMove", [held])
        event("touchStart", [held, finger(1, 301, 356)])
        for i in range(10):
            event("touchMove", [held, finger(1, 301 - 13 * i, 356 - i * 5)])
        a.wait_for_timeout(710)
        event("touchEnd", [])
        a.wait_for_timeout(300)
        st = state()
        print("touch", st, flush=True)
        assert st[1] > -9.36 and st[3] > 0.14
        assert js("return h.stick[0]===0&&h.stick[1]===0")
        a.locator("#weatherBtn").tap()
        a.locator("[data-weather=storm]").tap()
        a.wait_for_timeout(750)
        snap("mobile-weather")
        a.locator("#mapBtn").tap()
        snap("mobile-map")
        a.locator("#hotspots button").nth(3).tap()
        assert abs(state()[1] - 16.8) < 0.05
        a.locator("#auto").tap()
        a.wait_for_timeout(750)
        assert state()[8]
        a.locator("#auto").tap()
        assert not state()[8]
    else:
        a.keyboard.down("w")
        a.wait_for_timeout(1080)
        a.keyboard.up("w")
        a.wait_for_timeout(260)
        st = state()
        assert st[1] > -8.37
        a.mouse.move(760, 372)
        a.mouse.down()
        a.mouse.move(500, 458, steps=8)
        a.mouse.up()
        assert state()[3] > 0.24 and state()[4] > 0.2
        a.mouse.wheel(0, -92)
        a.wait_for_timeout(190)
        assert js("return h.zoom<.99")
        a.keyboard.press("r")
        assert abs(state()[1] + 10.1) < 0.01
        a.keyboard.down("Shift")
        a.keyboard.down("w")
        a.wait_for_timeout(2320)
        a.keyboard.up("w")
        a.keyboard.up("Shift")
        a.wait_for_timeout(500)
        st = state()
        assert np.hypot(st[0] - 0.656, st[1] + 0.767) > 1.76
        assert js("return g.prints.length") > 0
        a.keyboard.press("r")
        a.mouse.click(828, 664)
        a.wait_for_timeout(410)
        assert state()[7] or state()[5] > 0.8
        a.keyboard.press("Space")
        a.keyboard.press("r")
        a.locator("#audio").click()
        assert a.locator("#audio").get_attribute("aria-pressed") == "true"
        assert js("return snd.ctx.state") == "running"
        a.keyboard.press("v")
        assert not js("return snd.enabled")
        a.locator("#weatherBtn").click()
        a.locator("[data-weather=still]").click()
        a.wait_for_timeout(2400)
        assert js("return s.snow===0&&s.flow===0")
        a.locator("[data-weather=storm]").click()
        a.wait_for_timeout(880)
        assert js("return s.snow>1.65&&s.flow>2.2")
        a.locator("#heading").fill("130")
        assert js("return s.direction") > 2.0
        snap("storm")
        a.locator("#freeze").click()
        before = js("return s.t")
        a.wait_for_timeout(340)
        assert js("return s.t") == before
        a.locator("#resetWeather").click()
        assert not js("return s.hold")
        a.keyboard.press("Escape")
        a.keyboard.press("h")
        assert a.locator("#reveal").is_visible()
        a.keyboard.press("h")
        if mode == "stock":
            a.keyboard.press("l")
            a.wait_for_timeout(300)
            print("pointer lock", a.evaluate("!!document.pointerLockElement"), flush=True)
            if a.evaluate("!!document.pointerLockElement"):
                old = state()[3]
                a.mouse.move(550, 460)
                a.mouse.move(720, 455)
                assert state()[3] != old
                a.evaluate("document.exitPointerLock()")
                a.wait_for_timeout(180)
        for k in (1, 2, 3, 4, 5):
            a.keyboard.press(str(k))
            a.wait_for_timeout(160)
            assert js("return l.signed(h.x,h.y)>.29")
            snap("view" + str(k))
        a.locator("#mapBtn").click()
        snap("map")
        a.locator("#hotspots button").nth(2).click()
        assert abs(state()[1] - 2.18) < 0.025
        a.keyboard.press("r")
        a.locator("#mapBtn").click()
        r = a.locator("#miniMap").bounding_box()
        a.mouse.click(r["x"] + 0.458 * r["width"], r["y"] + 0.472 * r["height"])
        a.wait_for_timeout(300)
        assert state()[7]
        a.keyboard.press("m")
        a.keyboard.press("Escape")
        a.keyboard.press("r")
        a.locator("#auto").click()
        st = state()
        started = time.perf_counter()
        a.wait_for_timeout(4350)
        end = state()
        result["autowalk_fps"] = round((end[6] - st[6]) / (time.perf_counter() - started), 2)
        assert end[8] and end[5] - st[5] > 5
        a.keyboard.press("s")
        assert not state()[8]
        print("FPS", result["autowalk_fps"], "pos", end[:3], flush=True)
        # The archive viewer exists only in the author's local build.
        for view in ["pano", "movie", "pairs"] if a.locator("#mediaBtn").count() else []:
            a.locator("#mediaBtn").click()
            a.locator("[data-mode=" + view + "]").click()
            a.wait_for_timeout(900)
            child = a.frames[-1]
            if view == "pairs":
                child.wait_for_selector("#pairs")
                child.locator("#swipe").click()
                for j in [0, 4, 8, 10]:
                    child.locator("#choice").select_option(str(j))
                    child.wait_for_function(
                        '()=>[...document.querySelectorAll("figure img")].every(e=>e.complete&&e.naturalWidth>0)'
                    )
            elif view == "movie":
                child.wait_for_function('document.querySelector("video").duration===18')
            else:
                child.wait_for_function('!!document.querySelector("#message").hidden')
            snap(view)
            a.locator("#back").click()
            a.wait_for_timeout(165)
            assert len(a.frames) == 1
        if mode == "stock":
            # Simulate losing the graphics context while looking around.
            old = state()
            js("g.gl.getExtension('WEBGL_lose_context').loseContext()")
            a.wait_for_function("streetTest.renderer.cpu===true", timeout=14000)
            a.wait_for_timeout(530)
            now = state()
            assert abs(now[0] - old[0]) < 0.06 and abs(now[1] - old[1]) < 0.06
            snap("recovered")
    assert not errors and not req, (errors, req)
    ctx.close()
    b.close()
    return result


if __name__ == "__main__":
    out = {}
    with sync_playwright() as p:
        for m in ["cpu", "stock", "touch-cpu", "touch"]:
            if m not in sys.argv and "all" not in sys.argv:
                continue
            out[m] = test(p, m)
    print(json.dumps(out, indent=2))
    (W / "qa.json").write_text(json.dumps(out, indent=2))
