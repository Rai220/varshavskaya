// Prints the line bank as {id: text} for cat_voice.py. The page itself reads CAT_LINES directly.
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const box = { performance, console, setTimeout, clearTimeout };
vm.createContext(box);
const code = fs.readFileSync(path.join(__dirname, "cat_talk.js"), "utf8");
const bank = vm.runInContext(code + "\n;CAT_LINES", box);
const out = {};
for (const list of Object.values(bank)) for (const { id, text } of list) out[id] = text;
process.stdout.write(JSON.stringify(out, null, 1));
