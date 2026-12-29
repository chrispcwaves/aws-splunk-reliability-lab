// Dependency-free DOM smoke harness for the dashboard's interaction logic.
// This is not a real browser/layout test.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const html = fs.readFileSync(path.join(__dirname, "..", "index.html"), "utf8");
const raw = html.match(/<script id="report" type="application\/json">([\s\S]+?)<\/script>/)[1];
const script = [...html.matchAll(/<script>([\s\S]+?)<\/script>/g)][0][1];
class Element {
  constructor(tag) { this.tag=tag; this.children=[]; this.style={}; this.listeners={}; this.value=""; this.textContent=""; }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children=children; }
  addEventListener(event,callback) { this.listeners[event]=callback; }
  dispatch(event) { this.listeners[event](); }
}
const ids = new Map();
const get = id => {if (!ids.has(id)) ids.set(id,new Element(id));return ids.get(id);};
get("report").textContent=raw;
get("phase").value="all";
get("status").value="all";
const sandbox = {document:{getElementById:get,createElement:tag=>new Element(tag)}};
vm.runInNewContext(script,sandbox);
assert.equal(get("requests").textContent,"180");
assert.equal(get("error").textContent,"8.89%");
assert.equal(get("coverage").textContent,"100%");
get("phase").value="portfolio-02-dependency";
get("phase").dispatch("change");
assert.equal(get("requests").textContent,"24");
assert.equal(get("error").textContent,"33.33%");
get("status").value="error";
get("status").dispatch("change");
assert.equal(get("rows").children.length,8);
get("rows").children[0].children[1].children[0].onclick();
assert.match(get("trace").textContent,/injected_dependency_failure/);
get("phase").value="portfolio-06-normal";
get("phase").dispatch("change");
assert.equal(get("error").textContent,"0%");
get("status").value="all";get("status").dispatch("change");
assert.equal(get("rows").children.length,10);
get("next").onclick();
assert.equal(get("page").textContent,"Page 2 of 3");
get("search").value="does-not-exist";get("search").dispatch("input");
assert.equal(get("rows").children[0].children[0].textContent,"No matching logs");
console.log("Dashboard smoke test passed: KPIs, filters, traces, pagination, empty state.");
