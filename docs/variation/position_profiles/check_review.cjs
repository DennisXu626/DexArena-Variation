/* Exercise the actual portable page in Chrome via a private DevTools pipe. */
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const { pathToFileURL, fileURLToPath } = require("node:url");
const { spawn } = require("node:child_process");
const { createHash } = require("node:crypto");
if (process.argv.length !== 4)
  throw Error("Usage: node check_review.cjs <index.html> <output-directory>");
const target = path.resolve(process.argv[2]);
const folder = path.resolve(process.argv[3]);
fs.mkdirSync(folder, { recursive: true });
const scratch = fs.mkdtempSync(path.join(os.tmpdir(), "dexarena-review-"));
const usr = path.join(scratch, "profile");
const chrome = spawn(
  process.env.CHROME_BIN || "google-chrome",
  [
    "--headless",
    "--no-sandbox",
    "--disable-gpu",
    "--disable-dev-shm-usage",
    "--no-first-run",
    "--disable-background-networking",
    "--disable-crash-reporter",
    "--disable-extensions",
    "--user-data-dir=" + usr,
    "--remote-debugging-pipe",
    "about:blank",
  ],
  {
    stdio: ["ignore", "ignore", "pipe", "pipe", "pipe"],
    env: {
      ...process.env,
      XDG_CONFIG_HOME: scratch,
      XDG_CACHE_HOME: scratch,
    },
  },
);
let nextId = 0,
  remainder = Buffer.alloc(0);
const pending = new Map(),
  errors = [];
chrome.stdio[4].on("data", (chunk) => {
  remainder = Buffer.concat([remainder, chunk]);
  let end;
  while ((end = remainder.indexOf(0)) >= 0) {
    const msg = JSON.parse(remainder.subarray(0, end));
    remainder = remainder.subarray(end + 1);
    if (msg.id) {
      const [yes, no] = pending.get(msg.id) || [];
      pending.delete(msg.id);
      if (yes) (msg.error ? no : yes)(msg.error || msg.result);
    }
    if (msg.method === "Runtime.exceptionThrown")
      errors.push(msg.params.exceptionDetails.text);
  }
});
let browserLog = "";
chrome.stderr.on("data", (chunk) => {
  browserLog = (browserLog + chunk).slice(-4000);
});
function failed(error) {
  for (const [, reject] of pending.values()) reject(error);
  pending.clear();
}
chrome.once("error", failed);
chrome.stdio[3].on("error", failed);
chrome.stdio[4].on("error", failed);
chrome.once("close", (code) => {
  failed(Error("Chrome exited " + code + " " + browserLog));
  fs.rmSync(scratch, { recursive: true, force: true, maxRetries: 3 });
});
function call(method, params = {}, sessionId) {
  return new Promise((res, rej) => {
    const id = ++nextId;
    pending.set(id, [res, rej]);
    chrome.stdio[3].write(
      JSON.stringify({ id, method, params, sessionId }) + "\0",
    );
  });
}
const pause = (ms) => new Promise((r) => setTimeout(r, ms));
function check(flag, msg) {
  if (!flag) throw Error(msg);
}
async function run() {
  const { targetId } = await call("Target.createTarget", {
    url: "about:blank",
  });
  const { sessionId } = await call("Target.attachToTarget", {
    targetId,
    flatten: true,
  });
  const c = (m, p) => call(m, p, sessionId);
  const ev = async (expression) => {
    const v = await c("Runtime.evaluate", {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    if (v.exceptionDetails) throw Error(JSON.stringify(v.exceptionDetails));
    return v.result.value;
  };
  await c("Page.enable");
  await c("Runtime.enable");
  let res = [];
  for (const [width, height] of [
    [1440, 960],
    [390, 844],
  ]) {
    await c("Emulation.setDeviceMetricsOverride", {
      width,
      height,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await c("Page.navigate", { url: pathToFileURL(target).href });
    for (let k = 0; k < 100; k++) {
      if (
        await ev(
          'document.readyState==="complete" && !!document.querySelector("#records button") && document.querySelector("#chart").naturalWidth>0',
        )
      )
        break;
      await pause(100);
    }
    await ev("document.fonts.ready.then(()=>window.scrollTo(0,0))");
    const size = await ev(
      '({width:document.documentElement.scrollWidth,client:document.documentElement.clientWidth,viewport:innerWidth,heading:document.querySelector("h1").textContent,images:[...document.images].map(i=>i.naturalWidth)})',
    );
    check(
      size.width === size.client &&
        size.viewport === width &&
        size.images.every((x) => x > 0),
      JSON.stringify(size),
    );
    const { data } = await c("Page.captureScreenshot", { format: "png" });
    const screen = path.join(folder, width + ".png");
    fs.writeFileSync(screen, Buffer.from(data, "base64"));
    const result = await ev(`(async()=>{
    const fire=(id,value)=>{const e=document.getElementById(id);e.value=value;e.dispatchEvent(new Event(id==="query"?"input":"change"))};
    const original=JSON.parse(document.getElementById("payload").textContent);
    const links=[...document.querySelectorAll('a[href]')].map(a=>a.href);
    const absent=links.filter(h=>h.includes("index.html#") && !h.includes("#sample=") && !document.getElementById(decodeURIComponent(h.split("#")[1])));
    const frameGroups=[...document.querySelectorAll("details.film:has(.filmframes)")];let renderedFrames=0;
    for(const group of frameGroups){group.open=true;const frames=[...group.querySelectorAll("figure")];
      if(frames.length!==3 || !frames[2].textContent.toLowerCase().includes("native success"))throw Error("Incomplete action frames");
      for(const frame of frames){const im=frame.querySelector("img");await im.decode();if(!im.naturalWidth)throw Error("Blank action frame");renderedFrames++}
      group.open=false}
    frameGroups[0].open=true;
    const fixtureLinks=[...document.querySelectorAll('a[href^="#sample="]')];
    const ids=new Set(original.rows.filter(r=>r.kind==="joint").map(r=>r.id));
    if(fixtureLinks.length!==ids.size || fixtureLinks.some(a=>!ids.has(decodeURIComponent(a.hash.slice(8)))))throw Error("Incomplete joint request matrix");
    const chartCases=[];for(const v of original.charts){
      for(const [id,key] of [["chartStage","stage"],["chartMode","mode"],["chartRole","role"],["chartAxis","axis"]])fire(id,v[key]);
      const im=document.getElementById("chart");await im.decode();chartCases.push(im.naturalWidth>0 && im.alt===v.stage+" "+v.mode+" "+v.role+" "+v.axis+" boundary sheet" && document.querySelector("#chartLink").getAttribute("href")===v.path);
      links.push(document.querySelector("#chartLink").href)}
    document.querySelector("#next").click();const page2=document.querySelector("#count").textContent;document.querySelector("#prev").click();
    for(const id of ["stage","mode","outcome"])fire(id,"");
    fire("outcome","Mismatch");const empty=document.querySelector("#count").textContent;
    fire("outcome","Refused");const refused=document.querySelector("#count").textContent;
    document.querySelector("#records button").click();const reason=document.querySelector("#detail").textContent,hash=location.hash;
    fire("query","absolutely-no-such-case");const emptySearch=document.querySelector("#count").textContent;
    const examples=[...document.querySelectorAll(".example")].map(b=>{b.click();return document.querySelector("#records button")!==null});
    return {page2,empty,emptySearch,refused,expectedRefused:original.rows.filter(r=>!r.accepted).length,
      detail:reason.includes("State, record and stream preserved"),hash,examples,chartCases,renderedFrames,jointLinks:fixtureLinks.length,absent,links:[...new Set(links)]}
  })()`);
    check(
      result.chartCases.every(Boolean) &&
        result.chartCases.length > 0 &&
        result.detail &&
        result.examples.every(Boolean) &&
        !result.absent.length,
      "visual controls",
    );
    check(
      result.empty === "0 matching rows" &&
        result.emptySearch === result.empty &&
        result.page2.startsWith("8–") &&
        result.refused.endsWith("of " + result.expectedRefused + " rows"),
      "filter counts",
    );
    const paths = result.links
      .filter((h) => h.startsWith("file:"))
      .map((h) => fileURLToPath(new URL(h)));
    const missing = [...new Set(paths)].filter((p) => !fs.existsSync(p));
    // The evidence index already exists on the family branch before this run.
    check(!missing.length, "Missing link: " + missing.join(","));
    await c("Page.navigate", { url: "about:blank" });
    await c("Page.navigate", { url: pathToFileURL(target).href + result.hash });
    for (let k = 0; k < 40; k++) {
      if (
        await ev(
          'document.querySelector("#detail")?.textContent.includes("Reset rollback")',
        )
      )
        break;
      await pause(80);
    }
    check(
      await ev(
        'document.querySelector("#detail").textContent.includes("Reset rollback")',
      ),
      "deep-linked refusal",
    );
    check(
      await ev(
        "document.documentElement.scrollWidth===document.documentElement.clientWidth",
      ),
      "detail overflows",
    );
    for (const bad of ["missing-sample", "%broken"]) {
      await ev('location.hash="#sample="+' + JSON.stringify(bad));
      for (let i = 0; i < 20; i++) {
        if (
          await ev(
            'document.querySelector("#detail")?.textContent.includes("Sample unavailable")',
          )
        )
          break;
        await pause(30);
      }
      check(
        await ev(
          'document.querySelector("#detail").textContent.includes("Sample unavailable")',
        ),
        "invalid sample link",
      );
    }
    res.push({
      viewport: [width, height],
      page_width: size.width,
      decoded_charts: result.chartCases.length,
      named_queries: result.examples.length,
      decoded_action_frames: result.renderedFrames,
      joint_request_links: result.jointLinks,
      unique_local_links: new Set(paths).size,
      missing,
      refusal_filter: result.refused,
      pagination: result.page2,
      empty: result.empty,
      deep_link: result.hash,
      unknown_and_malformed_links: 2,
      screen_sha256: createHash("sha256")
        .update(Buffer.from(data, "base64"))
        .digest("hex"),
    });
  }
  check(!errors.length, JSON.stringify(errors));
  fs.writeFileSync(
    path.join(folder, "browser.json"),
    JSON.stringify(
      {
        browser: (await call("Browser.getVersion")).product,
        viewports: res,
        script_errors: errors,
      },
      null,
      2,
    ) + "\n",
  );
  console.log(
    target,
    "desktop and phone",
    res.length,
    "/ 2",
    res.map((r) => r.decoded_charts),
  );
}
const timer = setTimeout(() => {
  console.error("Browser task timed out");
  chrome.kill();
  process.exit(2);
}, 90000);
run()
  .then(() => {
    clearTimeout(timer);
    chrome.kill();
  })
  .catch((err) => {
    clearTimeout(timer);
    console.error(err);
    chrome.kill();
    process.exitCode = 1;
  });
