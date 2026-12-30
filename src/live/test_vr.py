"""Headless Chrome. Check the actual app with IWER, no hardware or modifications to the browser profile."""

import io
import json
import math
import os
import re
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from browser import launch
from PIL import Image
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
W = ROOT / "work/vr"
W.mkdir(parents=True, exist_ok=True)
LOCAL = next((p for p in [ROOT / "varshavskaya.html"] if p.is_file()), ROOT / "work/live/walk.html")
SITE = os.environ.get("SITE", LOCAL.as_uri())
# npm install iwer, or a path in IWER
IWER = Path(os.environ.get("IWER") or next((p for p in [ROOT.parent.parent / "vr/ps_vr2_room/vendor/iwer.module.min.js"] if p.is_file()), ROOT / "node_modules/iwer/build/iwer.module.min.js"))


def device():
    # The emulator exists only in this page's isolated testing context.
    code, names = IWER.read_text().rsplit("export{", 1)

    def pick(name):
        return re.search(r"([\w$]+) as " + name + r"[,}]", names)[1]

    profile = (Path(__file__).parent / "sense_device.js").read_text()
    return (
        "(()=>{"
        + code
        + ";"
        + profile
        + f""";installSenseTest({pick("XRDevice")},{pick("generic")});}})()"""
    )


def test(p, mode):
    xr = mode == "xr"
    cpu = "cpu" in mode
    phone = "touch" in mode
    b = launch(p, webgl=not cpu)
    a = b.new_page(
        viewport={"width": 390, "height": 844} if phone else {"width": 1350, "height": 736},
        has_touch=phone,
        offline=SITE.startswith("file:"),
    )
    errors = []
    responses = []
    if xr:
        a.add_init_script(device())
    a.set_default_timeout(45000)
    a.on("console", lambda m: errors.append(m.text[:500]) if m.type == "error" else None)
    a.on("pageerror", lambda e: errors.append(str(e)[:500]))
    a.on("response", lambda r: responses.append((r.status, r.url[:130])))
    a.goto(SITE + "#test")
    a.wait_for_function("window.streetTest&&streetTest.frames>4")

    def js(code):
        return a.evaluate(
            "()=>{const {hero:h,renderer:g,sky:s,level:l,vr:v}=streetTest,c=window.device?.controllers;"
            + code
            + "}"
        )

    def snap(tag, eyes=False):
        data = a.screenshot(path=W / f"{mode}-{tag}.jpg", type="jpeg", quality=96)
        im = np.array(Image.open(io.BytesIO(data))).astype(float)
        assert im.std() > 12
        if eyes:
            y, x, _ = im.shape
            L, R = im[y // 6 : -y // 6, : x // 2], im[y // 6 : -y // 6, -(x // 2) :]
            assert min(L.std(), R.std()) > 16
            diff = np.abs(L - R).mean()
            assert 0.6 < diff < 65, diff
            return round(float(diff), 3)

    def tick(n=300):
        a.wait_for_timeout(n)

    def click(id):
        el = a.locator(id)
        if phone:
            el.tap()
        else:
            el.click()

    report = {"mode": mode, "version": b.version, "address": SITE}
    print(mode, SITE, flush=True)
    assert js("return !!g.cpu") == cpu
    if SITE.startswith("http"):
        assert a.locator("#mediaBtn,#archiveData,[data-mode]").count() == 0
    if SITE.startswith("https:"):
        assert js("return isSecureContext")
    snap("first")
    if xr:
        click("#vrBtn")
        a.wait_for_function("streetTest.vr.available")
        snap("panel")
        click("#enterXR")
        a.wait_for_function("streetTest.vr.frames>=20")
        assert len(js("return v.eyeViews")) == 2
        report["test_config"] = "PS VR2 PC / synthetic xr-standard Sense inputs"
        requests = js("return xrRequests")
        assert requests[-1] == {
            "mode": "immersive-vr",
            "features": {"requiredFeatures": ["local-floor"]},
        }, requests
        report["source_layout"] = js(
            "return Array.from(v.session.inputSources,s=>[s.handedness,s.gamepad?.mapping,s.gamepad?.buttons.length])"
        )
        assert sorted(report["source_layout"]) == [
            ["left", "xr-standard", 6],
            ["right", "xr-standard", 6],
        ]
        assert js("return !g.gl.getError()")
        report["ipd"] = js("return Math.hypot(...v.eyeViews[1].eye.map((x,i)=>x-v.eyeViews[0].eye[i]))")
        assert 0.058 < report["ipd"] < 0.071
        report["eye_delta"] = snap("head", True)
        baseline = js("return [h.x,h.y,h.z,h.yaw,h.pitch,streetTest.frames]")
        js(
            "device.position.x+=.32;device.position.y-=.13;device.quaternion.set(-.08,.19,.06,Math.sqrt(1-.19**2-.08**2-.06**2))"
        )
        tick(330)
        after = js("return [h.x,h.y,h.z,h.yaw,h.pitch,streetTest.frames]")
        assert abs(after[0] - baseline[0] - 0.32) < 0.02 and abs(after[2] - baseline[2] + 0.13) < 0.04
        assert abs(after[3] - baseline[3]) > 0.29 and abs(after[4] - baseline[4]) > 0.09
        assert js("return Math.abs(v.eyeViews[0].basis[2])>.04")
        assert baseline[-1] == after[-1]
        js("c.left.updateAxis('thumbstick','y-axis',-1)")
        tick(700)
        js("c.left.updateAxis('thumbstick','y-axis',0);c.right.updateAxis('thumbstick','x-axis',1)")
        tick(510)
        moved = js("return [h.x,h.y,h.yaw]")
        report["stick_metres"] = math.dist(after[:2], moved[:2])
        report["turn_degrees"] = math.degrees(moved[2] - after[3])
        assert 0.48 < report["stick_metres"] < 3.1 and abs(report["turn_degrees"] - 30) < 0.03
        js(
            "c.right.updateAxis('thumbstick','x-axis',0);c.right.position.set(.31,1.16,-.38);c.right.quaternion.set(-.21,0,0,Math.sqrt(1-.21**2));c.right.updateButtonValue('trigger',1)"
        )
        a.wait_for_function("streetTest.vr.rays?.[0]?.valid")
        goal = js("return v.rays[0].hit")
        snap("target", True)
        js("c.right.updateButtonValue('trigger',0);c.left.updateButtonValue('squeeze',1)")
        tick(300)
        js("c.left.updateButtonValue('squeeze',0)")
        tick(180)
        assert js("return v.rays.length===0")
        js("c.right.updateButtonValue('squeeze',1)")
        tick(210)
        js("c.right.updateButtonValue('squeeze',0)")
        tick(180)
        pos = js("return [h.x,h.y]")
        assert math.dist(goal[:2], pos) < 0.025
        report["teleport_metres"] = math.dist(moved[:2], pos)
        assert report["teleport_metres"] > 1
        js("c.right.quaternion.set(.34,0,0,Math.sqrt(1-.34**2));c.right.updateButtonValue('trigger',1)")
        a.wait_for_function("streetTest.vr.rays[0]&&!streetTest.vr.rays[0].valid")
        js("c.right.updateButtonValue('trigger',0)")
        tick()
        assert math.dist(js("return [h.x,h.y]"), pos) < 0.025
        assert js("return !g.gl.getError()")
        js("c.right.updateButtonValue('cross',1)")
        a.wait_for_function("streetTest.sky.hold")
        frozen = js("return s.t")
        tick(280)
        assert js("return s.t") == frozen
        js("c.right.updateButtonValue('cross',0)")
        tick(95)
        js("c.left.updateButtonValue('square',1)")
        a.wait_for_function("!streetTest.sky.hold")
        js("c.left.updateButtonValue('square',0);c.right.updateButtonValue('circle',1)")
        a.wait_for_function("Math.abs(streetTest.hero.y+10.1)<.01")
        js("c.right.updateButtonValue('circle',0)")
        tick(240)
        assert js("return Math.abs(h.x-.78)<.05 && Math.abs(h.yaw)<.02")
        report["face_controls"] = True
        report["frames"] = js("return v.frames")
        js("return v.finish()")
        tick()
        assert js("return !v.session && !v.failure && !g.gl.getError() && g.h<1200 && g.canvas.width===Math.max(g.w,g.present?g.present[0]:0)")
        assert js("return streetTest.frames") > after[-1]
        snap("exit")
        click("#vrBtn")
        click("#enterXR")
        a.wait_for_function("streetTest.vr.frames>=12")
        # Supply the synthetic XR swapchain, without overriding the app's default
        # quality. A large output viewport alone does not prove scene resolution.
        assert js("return v.percent===100 && document.querySelector('#vrQuality').value==='100'")
        js("g.canvas.width=4000;g.canvas.height=2040;window.previousFrame=v.frames")
        a.wait_for_function("streetTest.vr.frames>=previousFrame+5")
        report["views"] = js("return v.eyeViews.map(e=>[e.side,e.viewport.width,e.viewport.height])")
        report["hdr_size"] = js("return [g.w,g.h]")
        print("full stereo", report["views"], report["hdr_size"], flush=True)
        assert report["views"] == [["left", 2000, 2040], ["right", 2000, 2040]]
        assert report["hdr_size"] == [2000, 2040] and js("return !g.gl.getError()")
        assert js("return g.main.w===2000 && g.main.h===2040")
        snap("sense", True)
        report["r3"] = []
        for percent, width, height in [(125, 2500, 2550), (80, 1600, 1632), (100, 2000, 2040)]:
            js("c.right.updateButtonValue('thumbstick',1)")
            a.wait_for_function("p=>streetTest.vr.resolution?.percent===p", arg=percent, timeout=6000)
            tick(200)
            js("c.right.updateButtonValue('thumbstick',0)")
            tick(155)
            assert js("return v.percent") == percent
            assert js("return [g.main.w,g.main.h]") == [width, height]
            assert js("return !!v.notice && g.gl.getError()===0")
            assert (
                js("return v.eyeViews.map(e=>[e.side,e.viewport.width,e.viewport.height])")
                == report["views"]
            )
            report["r3"].append(js("return v.resolution"))
            if percent == 125:
                snap("supersampling", True)
        js("return v.session.end()")
        tick()
        assert js("return !v.session && !v.failure && !g.gl.getError()")
        js("window.failFloor=true")
        click("#vrBtn")
        assert "2000 × 2040" in a.locator("#vrResult").inner_text()
        snap("last-resolution")
        click("#enterXR")
        a.wait_for_function(
            "window.failedSessionClosed && !streetTest.vr.session && !streetTest.vr.pending"
        )
        a.wait_for_function("!!document.querySelector('#street.ready')")
        before = js("return streetTest.frames")
        tick()
        assert js("return streetTest.frames") > before
        report["failed_start_recovered"] = True
    else:
        click("#audio")
        js("""window.stepsHeard=[];const play=streetTest.sound.step.bind(streetTest.sound);
          streetTest.sound.step=(...args)=>{stepsHeard.push(args);play(...args)}""")
        # C calls the cat. His paw prints carry a flag, the visitor has not left any yet.
        a.keyboard.press("b")
        a.keyboard.press("c")
        tick(480)
        assert js("return !stepsHeard.length && !g.prints.some(p=>!p[g.cpu?3:5]) && !document.querySelector('.panel:not([hidden])')")
        click("#mapBtn")
        snap("map")
        click("#map [data-close]")
        a.keyboard.down("w")
        a.wait_for_function("stepsHeard.length>0 && streetTest.renderer.prints.some(p=>!p[streetTest.renderer.cpu?3:5])", timeout=6000)
        a.keyboard.up("w")
        steps = js("return stepsHeard")
        assert all(len(t) == 3 and abs(t[1]) == 1 for t in steps)
        report["footsteps"] = len(steps)
        a.keyboard.press("r")
        tick()
        click("#vrBtn")
        snap("panel")
        if cpu:
            assert not a.locator("#enterXR").is_visible()
        if phone:
            a.set_viewport_size({"width": 844, "height": 390})
            tick()
        click("#splitStart")
        tick(720)
        assert js("return v.split && g.canvas.width===2*g.w")
        report["eye_delta"] = snap("split", True)
        pos = js("return [h.x,h.y]")
        if phone:
            js("v.orient({alpha:10,beta:89,gamma:10});v.orient({alpha:30,beta:99,gamma:10})")
            assert js("return Math.abs(h.yaw)>.22 && h.pitch>.08")
            a.touchscreen.tap(242, 221)
        else:
            a.keyboard.down("w")
            tick(440)
            a.keyboard.up("w")
        tick(610)
        assert math.dist(js("return [h.x,h.y]"), pos) > 0.25
        click("#splitEnd")
        tick()
        assert js("return !v.split && g.canvas.width===g.w")
        click("#weatherBtn")
        click("[data-weather=storm]")
        tick(590)
        assert js("return s.snow>1.4 && s.gust>0")
        if not cpu:
            assert js("return !g.gl.getError()")
    assert not errors, errors
    assert not [r for r in responses if r[0] >= 400], responses
    report["responses"] = len(responses)
    print(report, flush=True)
    b.close()
    return report


if __name__ == "__main__":
    with sync_playwright() as p:
        output = [test(p, n) for n in (sys.argv[1:] or ["xr", "desktop", "touch-cpu", "touch"])]
    (W / "verified-vr.json").write_text(json.dumps(output, indent=2))
