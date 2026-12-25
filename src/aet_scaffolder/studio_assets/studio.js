"use strict";
const $ = id => document.getElementById(id);
const fragment = location.hash.slice(1);
if (fragment) { sessionStorage.setItem("aet-studio-session", fragment); history.replaceState(null, "", "/"); }
const token = fragment || sessionStorage.getItem("aet-studio-session") || "";
let templates = [], approval = null, approvedPlan = null, revision = 0;
let agentStatus = "stopped", agentBusy = false, asking = false, buildStatus = "idle";
// Documents held by the Studio server: {sha256, passages, bytes, files}, or null when it holds none.
let corpus = null, documentsBusy = false;
function setCorpus(held) { corpus = held.sha256 ? held : null; }
async function api(path, body) {
  const options = {headers: {Authorization: "Bearer " + token}};
  if (body !== undefined) { options.method = "POST"; options.headers["Content-Type"] = "application/json"; options.body = JSON.stringify(body); }
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw Error(data.error || "Request failed");
  return data;
}
function error(err) { $("error").textContent = err.message; }
function options(id, values) { $(id).replaceChildren(...values.map(v => new Option(v.label, v.value))); }
function updateTemplates() {
  options("template", templates.filter(t => t.framework === $("framework").value).map(t => ({value:t.template,label:t.template})));
  updateProvider();
}
function updateProvider() {
  const spec = templates.find(t => t.template === $("template").value);
  options("provider", spec.providers.map(v => ({value:v,label:v === "mock" ? "Mock (offline)" : v})));
  $("description").textContent = spec.description;
  renderRag();
  providerChanged();
}
function selectedProviderFields(template = $("template").value, provider = $("provider").value) {
  return templates.find(t => t.template === template)?.provider_fields?.[provider] || [];
}
function renderProviderFields() {
  const fields = selectedProviderFields();
  $("cloud-settings").hidden = fields.length === 0;
  $("provider-fields").replaceChildren(...fields.map(field => {
    const label = document.createElement("label");
    label.textContent = field.label + (field.required_for_live_use ? " (required for live use)" : " (optional)");
    const input = document.createElement("input");
    input.id = "setting-" + field.key;
    input.dataset.key = field.key;
    input.type = "text"; input.autocomplete = "off"; input.spellcheck = false;
    input.maxLength = field.kind === "https-origin" ? 270 : field.kind === "version" ? 64 : 160;
    if (field.kind === "https-origin") input.placeholder = "https://example.openai.azure.com";
    label.append(input); return label;
  }));
}
function ragOptions() { return templates.find(t => t.template === $("template").value)?.rag_options || null; }
function renderRag() {
  const rag = ragOptions(), topK = $("top-k");
  $("rag-settings").hidden = !rag;
  // A disabled input is skipped by form validation, so a hidden value cannot block Review.
  topK.disabled = !rag;
  if (!rag) return;
  const {min, max, default: initial} = rag.top_k, limits = rag.documents;
  topK.min = min; topK.max = max;
  if (!Number.isInteger(topK.valueAsNumber) || topK.valueAsNumber < min || topK.valueAsNumber > max) topK.value = initial;
  $("documents").accept = limits.extensions.join(",");
  $("documents-help").textContent = "Up to " + limits.max_files + " UTF-8 files (" + limits.extensions.join(", ") + "), " + formatBytes(limits.max_file_bytes) + " each. Together they can hold about " + formatBytes(limits.max_passages * limits.passage_characters) + " of ordinary text: at most " + limits.max_passages + " passages of up to " + limits.passage_characters + " characters. Search matches only a-z and 0-9, so questions in other scripts find nothing, and long text without spaces can be rejected. The files are copied into the generated project; do not add secrets or confidential text.";
  renderDocuments();
}
function formatBytes(bytes) { return bytes < 1000 ? bytes + " B" : Math.round(bytes / 100) / 10 + " KB"; }
function renderDocuments() {
  $("documents-status").textContent = documentsBusy ? "Updating documents..." : !corpus ? "Using the bundled sample documents" :
    "Using " + corpus.files.length + " uploaded (" + corpus.passages + " passages): " + corpus.files.map(f => f.name + " (" + formatBytes(f.bytes) + ")").join(", ");
}
async function readDocuments(files, limits) {
  if (files.length > limits.max_files) throw Error("Select at most " + limits.max_files + " documents");
  const documents = [];
  for (const file of files) {
    if (!limits.extensions.some(extension => file.name.toLowerCase().endsWith(extension))) throw Error(file.name + ": only " + limits.extensions.join(" and ") + " files are supported");
    if (file.size > limits.max_file_bytes) throw Error(file.name + ": larger than " + formatBytes(limits.max_file_bytes));
    const content = await file.arrayBuffer();
    // Keep any byte-order mark, as the command line does, so the same file gives the same hash.
    try { documents.push({name:file.name,text:new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(content)}); }
    catch { throw Error(file.name + ": not valid UTF-8 text"); }
  }
  if (new TextEncoder().encode(JSON.stringify({documents})).length > limits.max_request_bytes) throw Error("The documents are too large together; the limit is " + formatBytes(limits.max_request_bytes));
  return documents;
}
// Controls stay locked until the server answers, so uploads cannot overlap or arrive out of order.
// After a failure the previous documents stay selected; the server rejects a plan whose hash it does not hold.
async function updateDocuments(prepare) {
  documentsBusy = true; invalidate(); $("error").textContent = ""; renderDocuments(); updateControls();
  try { setCorpus(await api("/api/documents",{documents:await prepare()})); }
  catch (err) { error(err); }
  finally { documentsBusy = false; renderDocuments(); updateControls(); }
}
function updateControls() {
  const locked = buildStatus === "running" || agentStatus !== "stopped" || agentBusy || documentsBusy;
  $("review").disabled = locked;
  $("documents").disabled = locked;
  $("documents-remove").disabled = locked || !corpus;
}
function providerChanged() { renderProviderFields(); const mock = $("provider").value === "mock"; $("model-label").hidden = $("provider").value !== "ollama"; $("provision").disabled = !mock; if (!mock) $("provision").checked = false; invalidate(); }
function invalidate() { revision++; approval = null; approvedPlan = null; $("plan-section").hidden = true; $("consent").checked = false; $("execute").disabled = true; }
function configuration() { const config = {name:$("name").value,template:$("template").value,provider:$("provider").value,provision:$("provision").checked,interpreter_id:$("interpreter").value}; if (config.provider === "ollama" && $("model").value.trim()) config.model = $("model").value.trim(); const settings = Object.fromEntries([...$("provider-fields").querySelectorAll("input")].filter(i => i.value !== "").map(i => [i.dataset.key,i.value])); if (Object.keys(settings).length) config.provider_settings = settings; if (ragOptions()) { config.rag_settings = {top_k:$("top-k").valueAsNumber}; if (corpus) config.documents = corpus.sha256; } return config; }
$("framework").addEventListener("change", updateTemplates);
$("template").addEventListener("change", updateProvider);
$("provider").addEventListener("change", providerChanged);
$("config").addEventListener("input", invalidate);
$("documents").addEventListener("change", () => {
  const input = $("documents"), files = [...input.files];
  input.value = "";
  if (files.length && !input.disabled) updateDocuments(() => readDocuments(files, ragOptions().documents));
});
$("documents-remove").addEventListener("click", () => updateDocuments(() => []));
$("import").addEventListener("change", async () => {
  try {
    const file = $("import").files[0];
    if (!file) return;
    if (file.size > 8192) throw Error("Configuration is too large");
    const config = JSON.parse(await file.text());
    const required = ["name","provider","provision","schema_version","template"];
    const allowed = [...required,"model","provider_settings","rag_settings"];
    if (!config || typeof config !== "object" || Array.isArray(config) || !required.every(k => Object.hasOwn(config,k)) || Object.keys(config).some(k => !allowed.includes(k)) || config.schema_version !== 1 ||
        typeof config.name !== "string" || !/^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/.test(config.name) ||
        typeof config.provision !== "boolean" || ("model" in config && (config.provider !== "ollama" || typeof config.model !== "string" || !/^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$/.test(config.model)))) throw Error("Invalid configuration schema");
    const spec = templates.find(t => t.template === config.template);
    if (!spec || !spec.providers.includes(config.provider) || (config.provision && config.provider !== "mock")) throw Error("Unsupported configuration");
    const settings = Object.hasOwn(config,"provider_settings") ? config.provider_settings : {};
    const keys = new Set(selectedProviderFields(config.template,config.provider).map(f => f.key));
    if (!settings || typeof settings !== "object" || Array.isArray(settings) || Object.entries(settings).some(([k,v]) => !keys.has(k) || typeof v !== "string" || !v || v.length > 270 || /[\r\n]/.test(v))) throw Error("Invalid provider settings; do not import credentials");
    const topK = spec.rag_options?.top_k, rag = config.rag_settings;
    if (Object.hasOwn(config,"rag_settings") && (!topK || !rag || Object.keys(rag).join() !== "top_k" || !Number.isInteger(rag.top_k) || rag.top_k < topK.min || rag.top_k > topK.max)) throw Error("Invalid RAG settings");
    $("name").value = config.name;
    $("framework").value = spec.framework; updateTemplates();
    $("template").value = config.template; updateProvider();
    $("provider").value = config.provider; providerChanged();
    $("provision").checked = config.provision;
    $("model").value = config.model || "";
    for (const [key,value] of Object.entries(settings)) $("setting-"+key).value = value;
    if (topK) $("top-k").value = rag ? rag.top_k : topK.default;
    invalidate(); $("error").textContent = "";
  } catch (err) { error(err); }
  finally { $("import").value = ""; }
});
$("config").addEventListener("submit", async event => {
  event.preventDefault(); invalidate(); $("error").textContent = "";
  const requestedRevision = revision;
  try { const data = await api("/api/plan", configuration()); if (requestedRevision !== revision) return; approval = data.approval; approvedPlan = data.plan; $("plan").textContent = JSON.stringify(data.plan,null,2); $("plan-section").hidden = false; } catch (err) { error(err); }
});
$("consent").addEventListener("change", () => { $("execute").disabled = !approval || !$("consent").checked; });
$("execute").addEventListener("click", async () => {
  const key = approval; approval = null; $("execute").disabled = true; $("error").textContent = "";
  try { render(await api("/api/execute",{approval:key})); } catch (err) { error(err); }
});
$("export").addEventListener("click", () => {
  if (!approvedPlan) return;
  const portable = {...approvedPlan.config}; delete portable.interpreter_id; delete portable.documents;
  const url = URL.createObjectURL(new Blob([JSON.stringify({schema_version:1,...portable},null,2)],{type:"application/json"}));
  const link = document.createElement("a"); link.href = url; link.download = "aet-config.json"; link.click(); URL.revokeObjectURL(url);
});
$("cancel").addEventListener("click", async () => { try { render(await api("/api/cancel",{})); } catch (err) { error(err); } });
function render(job) {
  $("status").textContent = job.status === "idle" ? "No job started." : [job.status,job.cancel_requested ? "Cancellation requested" : "",job.destination,job.error].filter(Boolean).join(" · ");
  $("events").replaceChildren(...job.events.map(e => { const li=document.createElement("li");li.textContent=e.stage+": "+e.status;return li; }));
  $("cancel").disabled = job.status !== "running" || !!job.cancel_requested;
  buildStatus = job.status;
  updateControls();
}
function renderAgent(agent) {
  agentStatus = agent.status;
  $("agent-status").textContent = agent.status;
  $("agent-start").disabled = agentBusy || !agent.can_start;
  $("agent-stop").disabled = agentBusy || agent.status === "stopped";
  $("question").disabled = agent.status !== "running";
  $("question").maxLength = agent.max_question_length || 2000;
  $("ask").disabled = asking || agentBusy || agent.status !== "running";
  updateControls();
}
async function agentAction(action) {
  agentBusy = true; $("agent-start").disabled = true; $("agent-stop").disabled = true; updateControls(); $("ask").disabled = true;
  $("error").textContent = ""; invalidate();
  try {
    const result = await api("/api/agent/"+action,{});
    $("answer").hidden = true;
    $("question").value = "";
    agentBusy = false; renderAgent(result);
  } catch (err) { error(err); agentBusy = false; }
}
$("agent-start").addEventListener("click", () => agentAction("start"));
$("agent-stop").addEventListener("click", () => agentAction("stop"));
$("ask-form").addEventListener("submit", async event => {
  event.preventDefault(); if (asking || agentStatus !== "running") return;
  asking = true; $("ask").disabled = true; $("error").textContent = "";
  try { const result = await api("/api/agent/ask",{question:$("question").value}); $("answer").textContent=JSON.stringify(result,null,2); $("answer").hidden=false; }
  catch (err) { error(err); }
  finally { asking=false; $("ask").disabled=agentStatus!=="running"; }
});
async function poll() { try { render(await api("/api/job")); renderAgent(await api("/api/agent")); } catch (err) { error(err); } finally { setTimeout(poll,1000); } }
(async () => { try { const data = await api("/api/capabilities"); setCorpus(await api("/api/documents")); templates=data.templates; options("interpreter",data.interpreters.map(i=>({value:i.id,label:i.version+" · "+i.path}))); $("interpreter").value=data.default_interpreter; $("python-note").textContent=data.rejected_interpreters.length ? "Some local interpreters were rejected. Check your launch configuration." : "Select a trusted interpreter. Use --python or --discover-python when launching Studio to add more."; updateControls(); $("workspace").textContent="Destination workspace: "+data.workspace; options("framework",[...new Set(templates.map(t=>t.framework))].map(v=>({value:v,label:v}))); updateTemplates(); poll(); } catch(err) { error(err); $("review").disabled=true; } })();