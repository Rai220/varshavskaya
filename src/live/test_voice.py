"""The recorded voice in the page: a real clip plays, the mouth follows it, silence with the sound off, babble without a clip."""
import sys
from pathlib import Path
from browser import launch
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
page = next((Path(x) for x in sys.argv[1:] if x.endswith(".html")), ROOT / "work/live/walk.html").resolve()
with sync_playwright() as p:
    b = launch(p, args=["--autoplay-policy=no-user-gesture-required"])
    a = b.new_page(viewport={"width": 1100, "height": 700})
    errors = []
    a.on("pageerror", lambda e: errors.append(str(e)))
    a.on("console", lambda m: errors.append(m.text[:300]) if m.type in ("error", "warning") else None)
    a.goto(page.as_uri() + "?cat=near#test")
    a.wait_for_function("window.streetTest&&streetTest.frames>5&&streetTest.catUI.present", timeout=40000)
    js = lambda c: a.evaluate("async()=>{const {cat,talk,sound,hero}=streetTest;" + c + "}")
    # Count what really starts: recorded clips and synthesised syllables.
    js("""window.heard={clips:[],syllables:0};const clip=sound.clip.bind(sound),kind=sound.cat.bind(sound);
      sound.clip=(b,o)=>{const r=clip(b,o);heard.clips.push([talk.line?.id||'',b.duration,!!r]);return r};
      sound.cat=(k,o)=>{if(k==='syllable')heard.syllables++;return kind(k,o)}""")
    js("talk.hush();talk.say('greet.first',{force:true})")
    a.wait_for_timeout(700)
    assert js("return heard.clips.length+heard.syllables") == 0, "speaks with the sound off"
    a.keyboard.press("v")
    a.wait_for_function("streetTest.sound.enabled")
    a.wait_for_timeout(1500)
    lines = js("return CAT_LINES['greet.first'].slice(0,3)")
    for line in lines:
        js(f"talk.finish();heard.clips.length=0;heard.syllables=0;window.mouth=[];talk.say({line!r},{{force:true}})")
        a.wait_for_function("heard.clips.length>0", timeout=4000)
        js("for(let i=0;i<150;i++){mouth.push(cat.talk);await new Promise(r=>setTimeout(r,16))}")
        r = js("return {clip:heard.clips[0],syllables:heard.syllables,top:Math.max(...mouth),shut:mouth.filter(v=>v<.12).length/mouth.length,text:talk.text}")
        print(line["id"], r)
        assert r["clip"][2] and r["clip"][1] > 1.2 and not r["syllables"], r
        assert r["top"] > 0.35 and 0.03 < r["shut"] < 0.9, "the mouth does not follow the voice"
    # A line without a recording is babbled, the bubble still shows its text.
    js("talk.finish();heard.clips.length=0;heard.syllables=0;talk.say({text:'Проверка строки без записи, мяу.'},{force:true})")
    a.wait_for_timeout(1600)
    r = js("return [heard.clips.length,heard.syllables,talk.text]")
    print("without a clip", r)
    assert r[0] == 0 and r[1] > 2
    a.keyboard.press("v")
    a.wait_for_timeout(300)
    assert not js("return sound.enabled") and not errors, errors
    print("voice passed")
    b.close()
