/*
 * ARC collector — bookmarklet logic (proof of concept).
 *
 * Runs on an archive object page, finds its IIIF manifest, grabs a bit of
 * context, and appends an ARC Record to a corpus kept in localStorage. A real
 * product would be a browser extension (extension storage works across origins;
 * a bookmarklet's localStorage is per-origin — see viewer/collector/index.html).
 */
(function () {
  "use strict";
  var KEY = "arc.corpus";

  function findManifest() {
    // 1) the idiomatic IIIF hint: a <link> to a JSON-LD manifest
    var links = document.querySelectorAll('link[type="application/ld+json"], link[rel="iiif"]');
    for (var i = 0; i < links.length; i++) {
      if (/manifest|iiif/i.test(links[i].href)) return links[i].href;
    }
    // 2) an explicit data attribute or an anchor mentioning a manifest
    var el = document.querySelector("[data-manifest]");
    if (el) return el.getAttribute("data-manifest");
    var a = document.querySelector('a[href*="manifest"]');
    if (a) return a.href;
    // 3) a global some viewers expose
    if (window.manifest || window.manifestUrl) return window.manifest || window.manifestUrl;
    // 4) fallback: ask
    return prompt("IIIF manifest URL for this object:") || null;
  }

  function meta(name) {
    var m = document.querySelector('meta[name="' + name + '"], meta[property="' + name + '"]');
    return m ? m.getAttribute("content") : null;
  }

  var manifest = findManifest();
  if (!manifest) return;

  var rec = {
    id: location.href,
    type: "Record",
    "arc:level": "item",
    label: { none: [meta("DC.title") || document.title || manifest] },
    homepage: [{ id: location.href, type: "Text" }],
    "arc:instantiations": [{
      type: "Instantiation",
      "arc:instantiationType": "image",
      "arc:original": { id: manifest, mediaType: "application/ld+json" },
      "arc:iiif": manifest
    }]
  };
  var ref = meta("DC.identifier");
  if (ref) rec["arc:sourceReference"] = ref;
  var date = meta("DC.date");
  if (date) rec["arc:date"] = { "dcterms:date": date };

  // a breadcrumb element can advertise the fonds → partOf (the archival bond)
  var fonds = document.querySelector("[data-fonds]");
  if (fonds) {
    rec.partOf = [{
      id: fonds.getAttribute("data-fonds-id") || fonds.getAttribute("data-fonds"),
      "arc:level": "fonds",
      label: { none: [fonds.getAttribute("data-fonds")] }
    }];
  }
  var holder = meta("DC.publisher");
  if (holder) rec["arc:holder"] = { label: { none: [holder] } };

  var corpus;
  try { corpus = JSON.parse(localStorage.getItem(KEY) || '{"items":[]}'); }
  catch (e) { corpus = { items: [] }; }
  var dup = corpus.items.some(function (r) { return r.id === rec.id; });
  if (!dup) corpus.items.push(rec);
  localStorage.setItem(KEY, JSON.stringify(corpus));

  // small toast panel
  var old = document.getElementById("arc-collector-toast");
  if (old) old.remove();
  var box = document.createElement("div");
  box.id = "arc-collector-toast";
  box.style.cssText =
    "position:fixed;right:16px;bottom:16px;z-index:2147483647;background:#f4f2ec;" +
    "color:#23262e;border:1px solid #d3cfc2;border-left:4px solid #9c2b1c;border-radius:10px;" +
    "padding:12px 14px;font:13px/1.4 system-ui,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.18);max-width:320px";
  var title = (rec.label.none[0] || "").slice(0, 60);
  box.innerHTML =
    '<div style="font-weight:600">' + (dup ? "Already in your ARC corpus" : "Added to your ARC corpus") + "</div>" +
    '<div style="color:#7c7768;margin:3px 0 8px">“' + title + '”</div>' +
    '<div style="font:12px ui-monospace,Menlo,monospace;color:#3a6a61">' + corpus.items.length + " item(s) collected</div>" +
    '<a href="' + location.origin + '/viewer/collector/my-corpus.html" ' +
    'style="display:inline-block;margin-top:8px;color:#9c2b1c;font-weight:600;text-decoration:none">View my corpus →</a>' +
    '<span onclick="this.parentNode.remove()" style="position:absolute;top:6px;right:10px;cursor:pointer;color:#7c7768">×</span>';
  box.style.position = "fixed";
  document.body.appendChild(box);
  setTimeout(function () { if (box.parentNode) box.style.opacity = "0.96"; }, 10);
})();
