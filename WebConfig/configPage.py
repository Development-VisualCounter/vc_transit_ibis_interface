"""The configuration page. It has no external files, because the vehicle network has no internet.
Keep this file ASCII only: use HTML entities or \\u escapes for other characters."""

HTML = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>transitIBISInterface configuration</title>
<style>
:root {
  --bg: #f4f5f7; --card: #fff; --text: #1d2330; --muted: #5d6675; --line: #dde1e7;
  --accent: #1f5fbf; --accent-text: #fff; --error: #b3261e; --error-bg: #fdecea;
  --warn-bg: #fff4d6; --warn-line: #e6c35c; --ok-bg: #e7f5ec; --ok-line: #79c094;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #15181e; --card: #1e232b; --text: #e6e9ee; --muted: #9aa3b2; --line: #333a45;
    --accent: #5b9bff; --accent-text: #0b1220; --error: #ff8a80; --error-bg: #3a1f1f;
    --warn-bg: #3a3220; --warn-line: #8a7434; --ok-bg: #1e3326; --ok-line: #3f7a55;
  }
}
* { box-sizing: border-box; }
body { margin: 0; font: 14px/1.45 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
       background: var(--bg); color: var(--text); padding-bottom: 80px; }
header { background: var(--card); border-bottom: 1px solid var(--line); padding: 14px 24px; }
header h1 { font-size: 18px; margin: 0 0 4px; }
.info { color: var(--muted); font-size: 13px; display: flex; flex-wrap: wrap; gap: 4px 18px; }
.info b { color: var(--text); font-weight: 600; }
main { max-width: 980px; margin: 0 auto; padding: 18px 24px; }
.banner { border: 1px solid var(--warn-line); background: var(--warn-bg); padding: 10px 14px;
          border-radius: 8px; margin-bottom: 14px; }
.banner.error { border-color: var(--error); background: var(--error-bg); }
.banner.ok { border-color: var(--ok-line); background: var(--ok-bg); }
nav { display: flex; gap: 4px; border-bottom: 1px solid var(--line); margin-bottom: 16px; }
nav button { border: 0; background: none; color: var(--muted); padding: 9px 14px; font: inherit;
             cursor: pointer; border-bottom: 2px solid transparent; }
nav button.active { color: var(--text); border-bottom-color: var(--accent); font-weight: 600; }
nav .badge { display: inline-block; margin-left: 6px; min-width: 18px; padding: 0 5px; border-radius: 9px;
             background: var(--error); color: #fff; font-size: 11px; line-height: 18px; text-align: center; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 16px 18px;
        margin-bottom: 16px; }
.card h2 { font-size: 15px; margin: 0 0 12px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 12px 20px; }
.field label { display: block; font-weight: 600; margin-bottom: 4px; }
.field .help { color: var(--muted); font-size: 12px; margin-top: 3px; }
td.muted { color: var(--muted); font-size: 12px; }
.field .err, td .err { color: var(--error); font-size: 12px; margin-top: 3px; }
input[type=text], input[type=number], input[type=password], select, textarea {
  width: 100%; padding: 7px 9px; border: 1px solid var(--line); border-radius: 6px;
  background: var(--bg); color: var(--text); font: inherit; }
input:focus, select:focus, textarea:focus { outline: 2px solid var(--accent); outline-offset: -1px; }
.invalid input, .invalid select, input.invalid { border-color: var(--error); }
.check { display: flex; align-items: center; gap: 8px; padding-top: 6px; }
table { width: 100%; border-collapse: collapse; }
th { text-align: left; font-size: 12px; color: var(--muted); font-weight: 600; padding: 4px 6px; }
td { padding: 4px 6px; vertical-align: top; }
textarea { font: 12px/1.4 ui-monospace, Consolas, monospace; min-height: 340px; resize: vertical; }
button.primary, button.secondary, button.link {
  font: inherit; border-radius: 6px; padding: 8px 16px; cursor: pointer; }
button.primary { background: var(--accent); color: var(--accent-text); border: 1px solid var(--accent);
                 font-weight: 600; }
button.secondary { background: var(--card); color: var(--text); border: 1px solid var(--line); }
button.link { background: none; border: 0; color: var(--accent); padding: 4px 6px; }
button:disabled { opacity: .5; cursor: default; }
.bar { position: fixed; left: 0; right: 0; bottom: 0; background: var(--card); border-top: 1px solid var(--line);
       padding: 12px 24px; display: flex; align-items: center; gap: 10px; }
.bar .status { flex: 1; color: var(--muted); }
.bar .status.dirty { color: var(--text); font-weight: 600; }
.overlay { position: fixed; inset: 0; background: rgba(0,0,0,.45); display: none; align-items: center;
           justify-content: center; z-index: 10; }
.overlay .box { background: var(--card); border-radius: 10px; padding: 22px 26px; max-width: 420px; }
.hidden { display: none; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
@media (max-width: 760px) { .two { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<header>
  <h1>transitIBISInterface configuration</h1>
  <div class="info" id="info">Loading&hellip;</div>
</header>
<main>
  <div id="banners"></div>
  <nav>
    <button data-tab="settings" class="active">Settings</button>
    <button data-tab="vdv">VDV</button>
    <button data-tab="doors">Doors</button>
    <button data-tab="access">Access</button>
    <button data-tab="advanced">Advanced (JSON)</button>
  </nav>
  <section id="tab-settings"></section>
  <section id="tab-vdv" class="hidden"></section>
  <section id="tab-doors" class="hidden">
    <div class="card">
      <h2>Doors (pcs_config.json)</h2>
      <p class="help" style="color:var(--muted);margin-top:-6px">Each counter finds its door by the last
        number of its own IP address.</p>
      <div class="grid" id="pcs-version"></div>
      <table style="margin-top:12px">
        <thead><tr><th>Name</th><th>Last number of the IP</th><th>Door number</th><th>Door ID</th>
          <th>Profile</th><th></th></tr></thead>
        <tbody id="doors"></tbody>
      </table>
      <div class="err" id="doors-error" style="color:var(--error)"></div>
      <button class="secondary" id="add-door" style="margin-top:10px">Add door</button>
    </div>
  </section>
  <section id="tab-access" class="hidden"></section>
  <section id="tab-advanced" class="hidden">
    <div class="banner">Edit the files directly. Passwords show as ******** and are kept unless you type a new
      one. Press <b>Apply to form</b>, then <b>Save and restart</b>.</div>
    <div class="two">
      <div class="card"><h2>app_config.json</h2><textarea id="raw-app" spellcheck="false"></textarea>
        <div class="err" id="raw-app-error" style="color:var(--error)"></div></div>
      <div class="card"><h2>pcs_config.json</h2><textarea id="raw-pcs" spellcheck="false"></textarea>
        <div class="err" id="raw-pcs-error" style="color:var(--error)"></div></div>
    </div>
    <button class="secondary" id="apply-raw">Apply to form</button>
  </section>
</main>
<div class="bar">
  <span class="status" id="status">No changes</span>
  <button class="secondary" id="restart">Restart service</button>
  <button class="secondary" id="reload">Discard changes</button>
  <button class="primary" id="save" disabled>Save and restart</button>
</div>
<div class="overlay" id="overlay"><div class="box"><h2 id="overlay-title" style="margin-top:0"></h2>
  <div id="overlay-text"></div></div></div>
<script>
(function () {
  "use strict";
  var server = null, state = null, original = null, errors = {}, newPassword = "", confirmPassword = "";

  function $(id) { return document.getElementById(id); }
  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (key) {
      if (key === "text") node.textContent = attrs[key];
      else if (key.slice(0, 2) === "on") node.addEventListener(key.slice(2), attrs[key]);
      else node.setAttribute(key, attrs[key]);
    });
    (children || []).forEach(function (child) { if (child) node.appendChild(child); });
    return node;
  }
  function copy(value) { return JSON.parse(JSON.stringify(value)); }
  function has(obj, path) {
    for (var i = 0; i < path.length; i++) {
      if (obj === null || typeof obj !== "object" || !(path[i] in obj)) return false;
      obj = obj[path[i]];
    }
    return true;
  }
  function get(obj, path) { return has(obj, path) ? path.reduce(function (o, k) { return o[k]; }, obj) : undefined; }
  function set(obj, path, value) {
    for (var i = 0; i < path.length - 1; i++) {
      if (obj[path[i]] === null || typeof obj[path[i]] !== "object") obj[path[i]] = {};
      obj = obj[path[i]];
    }
    obj[path[path.length - 1]] = value;
  }

  function api(method, url, body) {
    var options = { method: method, headers: {}, credentials: "same-origin" };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    // From the origin: a page opened as http://user:pass@host/ cannot fetch relative URLs.
    return fetch(location.origin + url, options).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        return { status: response.status, data: data };
      });
    });
  }

  // ---- form fields ----
  // vdv.object_classes: one row per sensor class, choosing the VDV ObjectClass that receives its counts.
  // vdv.object_classes: the ObjectClasses sent, one checkbox each, kept in the VDV order.
  function classListInput(field, value, key, onChange) {
    var chosen = {};
    (Array.isArray(value) ? value : Object.keys(value || {})).forEach(function (c) { chosen[c] = true; });
    var sources = {};
    (field.sources || []).forEach(function (pair) { sources[pair[0]] = pair[1]; });
    var summary = el("div", { "class": "help" });
    function current() { return field.vdv_classes.filter(function (c) { return chosen[c]; }); }
    function describe() {
      var sent = current();
      summary.textContent = sent.length ? "Sent: " + sent.join(", ") : "Nothing would be sent.";
    }
    var rows = field.vdv_classes.map(function (objectClass) {
      var box = el("input", { type: "checkbox", id: key + "." + objectClass });
      box.checked = !!chosen[objectClass];
      box.addEventListener("change", function () {
        if (box.checked) chosen[objectClass] = true; else delete chosen[objectClass];
        describe(); onChange(current());
      });
      return el("tr", {}, [el("td", {}, [box]),
        el("td", {}, [el("label", { "for": key + "." + objectClass, text: objectClass })]),
        el("td", { "class": "muted", text: sources[objectClass] || "" })]);
    });
    describe();
    return el("div", { id: key }, [
      el("table", { style: "max-width:620px" }, [
        el("thead", {}, [el("tr", {}, [el("th", { text: "Send" }), el("th", { text: "VDV ObjectClass" }),
          el("th", { text: "Counts from the sensor" })])]),
        el("tbody", {}, rows)]),
      summary]);
  }

  // show_if: [[path, value], ...]; a missing value counts as the default of the field at that path.
  function fieldAt(path) {
    var key = path.join("."), found = null;
    server.schema.app.forEach(function (section) {
      section.fields.forEach(function (f) { if (f.path.join(".") === key) found = f; });
    });
    return found;
  }
  function shown(field) {
    return (field.show_if || []).every(function (rule) {
      var other = fieldAt(rule[0]);
      var value = has(state.app, rule[0]) ? get(state.app, rule[0]) : (other ? other["default"] : undefined);
      return value === rule[1];
    });
  }
  function controls(key) {
    return server.schema.app.some(function (section) {
      return section.fields.some(function (f) {
        return (f.show_if || []).some(function (rule) { return rule[0].join(".") === key; });
      });
    });
  }

  function inputFor(field, data, key, onChange) {
    var present = has(data, field.path);
    var value = present ? get(data, field.path) : field["default"];
    var input;
    if (field.type === "class_list") return classListInput(field, value, key, onChange);
    if (field.type === "bool") {
      input = el("input", { type: "checkbox", id: key });
      input.checked = value === true;
      input.addEventListener("change", function () { onChange(input.checked); });
      return input;
    }
    if (field.type === "choice") {
      input = el("select", { id: key });
      var known = false;
      field.choices.forEach(function (choice, index) {
        var option = el("option", { value: String(index), text: choice[1] });
        if (choice[0] === value) { option.selected = true; known = true; }
        input.appendChild(option);
      });
      if (!known && value !== undefined) {
        input.insertBefore(el("option", { value: "current", text: "(current, not valid) " + value }), input.firstChild);
        input.value = "current";
      }
      input.addEventListener("change", function () {
        if (input.value !== "current") onChange(field.choices[Number(input.value)][0]);
      });
      return input;
    }
    var type = field.type === "int" ? "number" : field.type === "secret" ? "password" : "text";
    input = el("input", { type: type, id: key, autocomplete: "off" });
    if (field.type === "int") {
      if (field.min !== undefined) input.min = field.min;
      if (field.max !== undefined) input.max = field.max;
    }
    input.value = value === undefined || value === null ? "" : String(value);
    input.addEventListener("input", function () {
      var text = input.value;
      onChange(field.type === "int" && /^-?\d+$/.test(text.trim()) ? parseInt(text, 10) : text);
    });
    return input;
  }

  function fieldBlock(field, data, key, onChange) {
    var input = inputFor(field, data, key, onChange);
    var error = errors[key];
    var label = el("label", { "for": key, text: field.label });
    var block;
    if (field.type === "bool") {
      block = el("div", { "class": "field" }, [el("div", { "class": "check" }, [input, label])]);
    } else {
      block = el("div", { "class": "field" }, [label, input]);
    }
    if (field.help) block.appendChild(el("div", { "class": "help", text: field.help }));
    if (error) { block.classList.add("invalid"); block.appendChild(el("div", { "class": "err", text: error })); }
    return block;
  }

  function appField(section) {
    return function (field) {
      var key = field.path.join(".");
      return fieldBlock(field, state.app, key, function (value) {
        set(state.app, field.path, value); changed();
        // Fields that depend on this one appear or disappear.
        if (controls(key)) renderSections(section.tab);
      });
    };
  }

  function renderSections(tab) {
    var root = $("tab-" + tab);
    root.innerHTML = "";
    server.schema.app.forEach(function (section) {
      if (section.tab !== tab) return;
      var wide = section.fields.some(function (f) { return f.type === "class_list"; });
      var card = el("div", { "class": "card" }, [
        el("h2", { text: section.title }),
        el("div", { "class": wide ? "" : "grid" }, section.fields.filter(shown).map(appField(section)))
      ]);
      if (section.fixed) {
        card.appendChild(el("table", { style: "max-width:620px;margin-top:10px" }, [
          el("thead", {}, [el("tr", {}, [el("th", { text: "Service" }), el("th", { text: "Part" }),
            el("th", { text: "Version" })])]),
          el("tbody", {}, section.fixed.map(function (row) {
            return el("tr", {}, row.map(function (cell) { return el("td", { text: cell }); }));
          }))]));
        card.appendChild(el("div", { "class": "help", text: "Only one version of these is published: they cannot be changed." }));
      }
      root.appendChild(card);
    });
  }

  function renderAccess() {
    var root = $("tab-access");
    root.innerHTML = "";
    var section = server.schema.app.filter(function (s) { return s.tab === "access"; })[0];
    var pass = el("input", { type: "password", id: "new_password", autocomplete: "new-password" });
    pass.value = newPassword;
    pass.addEventListener("input", function () { newPassword = pass.value; changed(); });
    var again = el("input", { type: "password", id: "confirm_password", autocomplete: "new-password" });
    again.value = confirmPassword;
    again.addEventListener("input", function () { confirmPassword = again.value; changed(); });
    var passBlock = el("div", { "class": "field" }, [el("label", { "for": "new_password", text: "New password" }), pass,
      el("div", { "class": "help", text: "Empty to keep the current one. At least " + server.min_password_length +
        " characters. The browser will ask for it again after the restart." })]);
    if (errors.new_password) {
      passBlock.classList.add("invalid");
      passBlock.appendChild(el("div", { "class": "err", text: errors.new_password }));
    }
    root.appendChild(el("div", { "class": "card" }, [
      el("h2", { text: section.title }),
      el("div", { "class": "grid" }, section.fields.filter(shown).map(appField(section)).concat([passBlock,
        el("div", { "class": "field" }, [el("label", { "for": "confirm_password", text: "Repeat the new password" }),
          again])]))
    ]));
  }

  // ---- doors ----
  function doorList() {
    var doors = state.pcs.PCS && typeof state.pcs.PCS === "object" ? state.pcs.PCS : {};
    return Object.keys(doors).map(function (name) { return { name: name, data: doors[name] }; });
  }
  function storeDoors(list) {
    var doors = {};
    list.forEach(function (door) { doors[door.name] = door.data; });
    state.pcs.PCS = doors;
  }

  function renderDoors() {
    var versionField = server.schema.pcs.version;
    $("pcs-version").innerHTML = "";
    $("pcs-version").appendChild(fieldBlock(versionField, state.pcs, "pcs:PCS_CONFIG_VERSION", function (value) {
      set(state.pcs, versionField.path, value); changed();
    }));
    var body = $("doors");
    body.innerHTML = "";
    var list = doorList();
    list.forEach(function (door, index) {
      var row = el("tr");
      var nameInput = el("input", { type: "text", value: door.name });
      nameInput.addEventListener("change", function () {
        list[index].name = nameInput.value.trim(); storeDoors(list); changed(); renderDoors();
      });
      var nameCell = el("td", {}, [nameInput]);
      var nameError = errors["pcs:PCS." + door.name];
      if (nameError) { nameInput.classList.add("invalid"); nameCell.appendChild(el("div", { "class": "err", text: nameError })); }
      row.appendChild(nameCell);
      server.schema.pcs.door_fields.forEach(function (field) {
        var key = "pcs:PCS." + door.name + "." + field.path[0];
        var input = inputFor(field, door.data, key, function (value) {
          door.data[field.path[0]] = value; storeDoors(list); changed();
        });
        var cell = el("td", {}, [input]);
        if (errors[key]) { input.classList.add("invalid"); cell.appendChild(el("div", { "class": "err", text: errors[key] })); }
        row.appendChild(cell);
      });
      row.appendChild(el("td", {}, [el("button", { "class": "link", text: "Remove", onclick: function () {
        list.splice(index, 1); storeDoors(list); changed(); renderDoors();
      } })]));
      body.appendChild(row);
    });
    $("doors-error").textContent = errors["pcs:PCS"] || "";
  }

  $("add-door").addEventListener("click", function () {
    var list = doorList();
    var number = list.length + 1, name = "PCS01_D" + number;
    while (state.pcs.PCS && name in state.pcs.PCS) { number += 1; name = "PCS01_D" + number; }
    var profile = list.length ? list[list.length - 1].data.profile : "";
    list.push({ name: name, data: { ip_forth_octet: "", door_number: number, door_id: String(number), profile: profile } });
    storeDoors(list); changed(); renderDoors();
  });

  // ---- advanced ----
  function renderRaw() {
    $("raw-app").value = JSON.stringify(state.app, null, 2);
    $("raw-pcs").value = JSON.stringify(state.pcs, null, 2);
    $("raw-app-error").textContent = "";
    $("raw-pcs-error").textContent = "";
  }
  $("apply-raw").addEventListener("click", function () {
    var app, pcs, ok = true;
    try { app = JSON.parse($("raw-app").value); $("raw-app-error").textContent = ""; }
    catch (e) { $("raw-app-error").textContent = "Not valid JSON: " + e.message; ok = false; }
    try { pcs = JSON.parse($("raw-pcs").value); $("raw-pcs-error").textContent = ""; }
    catch (e) { $("raw-pcs-error").textContent = "Not valid JSON: " + e.message; ok = false; }
    if (!ok) return;
    state.app = app; state.pcs = pcs; changed(); renderAll();
    showTab("settings");
  });

  // ---- page ----
  function renderBanners() {
    var root = $("banners");
    root.innerHTML = "";
    if (server.default_password) {
      root.appendChild(el("div", { "class": "banner error" }, [document.createTextNode(
        "This page still uses the default password. Set your own in the Access tab.")]));
    }
    if (server.info && server.info.door === null) {
      root.appendChild(el("div", { "class": "banner error" }, [document.createTextNode(
        "No door matches this counter's IP address (" + (server.info.ip || "unknown") + "), so counting is stopped. " +
        "Add a door whose IP number is " + (server.info.ip_forth_octet || "the last number of the IP") + " in the Doors tab.")]));
    }
    var count = Object.keys(errors).length;
    if (count) {
      root.appendChild(el("div", { "class": "banner error" }, [document.createTextNode(
        "Nothing was saved: " + count + (count === 1 ? " value needs" : " values need") + " fixing. " +
        (errors[""] || errors.app || "") + " They are marked in red; the tabs show how many each has.")]));
    }
  }

  function renderInfo() {
    var info = server.info || {}, parts = [];
    [["Project", state.app.project_name], ["Version", info.version], ["IP", info.ip], ["Door", info.door],
     ["Serial number", info.serial_number]].forEach(function (pair) {
      if (pair[1] !== undefined && pair[1] !== null && pair[1] !== "") parts.push(pair);
    });
    $("info").innerHTML = "";
    parts.forEach(function (pair) {
      $("info").appendChild(el("span", {}, [document.createTextNode(pair[0] + ": "), el("b", { text: String(pair[1]) })]));
    });
  }

  function tabOf(errorKey) {
    if (errorKey.indexOf("pcs:") === 0) return "doors";
    if (errorKey === "new_password") return "access";
    var tab = "settings";
    server.schema.app.forEach(function (section) {
      section.fields.forEach(function (field) { if (field.path.join(".") === errorKey) tab = section.tab; });
    });
    return tab;
  }

  function renderTabs() {
    var counts = {};
    Object.keys(errors).forEach(function (key) { counts[tabOf(key)] = (counts[tabOf(key)] || 0) + 1; });
    Array.prototype.forEach.call(document.querySelectorAll("nav button"), function (button) {
      var name = button.getAttribute("data-tab");
      if (!button.getAttribute("data-label")) button.setAttribute("data-label", button.textContent);
      button.textContent = button.getAttribute("data-label");
      if (counts[name]) button.appendChild(el("span", { "class": "badge", text: String(counts[name]) }));
    });
  }

  function renderAll() {
    renderBanners(); renderTabs(); renderInfo(); renderSections("settings"); renderSections("vdv"); renderAccess();
    renderDoors(); renderRaw();
  }

  function isDirty() {
    return JSON.stringify(state) !== JSON.stringify(original) || newPassword !== "" || confirmPassword !== "";
  }
  function changed() {
    var dirty = isDirty();
    $("status").textContent = dirty ? "Unsaved changes" : "No changes";
    $("status").className = "status" + (dirty ? " dirty" : "");
    $("save").disabled = !dirty;
  }

  function showTab(name) {
    Array.prototype.forEach.call(document.querySelectorAll("nav button"), function (button) {
      button.classList.toggle("active", button.getAttribute("data-tab") === name);
      $("tab-" + button.getAttribute("data-tab")).classList.toggle("hidden", button.getAttribute("data-tab") !== name);
    });
    if (name === "advanced") renderRaw();
  }
  Array.prototype.forEach.call(document.querySelectorAll("nav button"), function (button) {
    button.addEventListener("click", function () { showTab(button.getAttribute("data-tab")); });
  });

  function overlay(title, text) {
    $("overlay-title").textContent = title;
    $("overlay-text").textContent = text;
    $("overlay").style.display = title ? "flex" : "none";
  }

  function waitForRestart(newPort) {
    // Same address unless the page port was changed.
    var url = newPort ? location.protocol + "//" + location.hostname + ":" + newPort + "/" : location.origin + "/";
    overlay("Restarting the service", "The page will reload when the service is back (about 15 seconds).");
    var started = Date.now();
    function poll() {
      fetch(url + "api/ping", { mode: "no-cors", cache: "no-store" }).then(function () {
        location.href = url;
      }, function () {
        if (Date.now() - started > 90000) {
          overlay("The service did not come back", "Open " + url + " again in a moment, or check the log on the counter.");
        } else {
          setTimeout(poll, 2000);
        }
      });
    }
    setTimeout(poll, 4000);
  }

  function load() {
    return api("GET", "/api/config").then(function (result) {
      if (result.status !== 200) throw new Error("HTTP " + result.status);
      server = result.data;
      state = { app: copy(server.app), pcs: copy(server.pcs) };
      original = copy(state);
      errors = {}; newPassword = ""; confirmPassword = "";
      renderAll(); changed();
    }).catch(function (error) {
      $("banners").innerHTML = "";
      $("banners").appendChild(el("div", { "class": "banner error", text: "Could not read the configuration: " + error.message }));
    });
  }

  $("reload").addEventListener("click", function () {
    if (!isDirty() || confirm("Discard your changes?")) load();
  });

  $("restart").addEventListener("click", function () {
    if (!confirm("Restart the service now? Counting stops for about 15 seconds.")) return;
    api("POST", "/api/restart", {}).then(function () { waitForRestart(null); });
  });

  $("save").addEventListener("click", function () {
    if (newPassword !== confirmPassword) {
      errors = { new_password: "The two passwords are different" };
      renderAll(); showTab("access"); return;
    }
    if (!confirm("Save the configuration and restart the service? Counting stops for about 15 seconds.")) return;
    var body = { app: state.app, pcs: state.pcs };
    if (newPassword) body.new_password = newPassword;
    $("save").disabled = true;
    api("POST", "/api/config", body).then(function (result) {
      if (result.status === 200 && result.data.restarting) {
        waitForRestart(result.data.web_port);
      } else if (result.status === 200) {
        load();
      } else {
        errors = (result.data && result.data.errors) || { "": "HTTP " + result.status };
        renderAll(); changed();
        var tabs = Object.keys(errors).map(tabOf);
        showTab(["settings", "vdv", "doors", "access"].filter(function (t) { return tabs.indexOf(t) >= 0; })[0] ||
                "settings");
        window.scrollTo(0, 0);
      }
    }).catch(function (error) {
      changed();
      alert("Could not save: " + error.message);
    });
  });

  window.addEventListener("beforeunload", function (event) {
    if (state && isDirty() && $("overlay").style.display !== "flex") { event.preventDefault(); event.returnValue = ""; }
  });

  load();
})();
</script>
</body>
</html>
'''
