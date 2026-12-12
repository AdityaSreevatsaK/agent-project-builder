"use strict";
const $ = id => document.getElementById(id);
const fragment = location.hash.slice(1);
if (fragment) { sessionStorage.setItem("aet-studio-session", fragment); history.replaceState(null, "", "/"); }
const token = fragment || sessionStorage.getItem("aet-studio-session") || "";
let templates = [], approval = null, approvedPlan = null, revision = 0;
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
  providerChanged();
}
function providerChanged() { const mock = $("provider").value === "mock"; $("model-label").hidden = $("provider").value !== "ollama"; $("provision").disabled = !mock; if (!mock) $("provision").checked = false; invalidate(); }
function invalidate() { revision++; approval = null; approvedPlan = null; $("plan-section").hidden = true; $("consent").checked = false; $("execute").disabled = true; }
function configuration() { const config = {name:$("name").value,template:$("template").value,provider:$("provider").value,provision:$("provision").checked,interpreter_id:$("interpreter").value}; if (config.provider === "ollama" && $("model").value.trim()) config.model = $("model").value.trim(); return config; }
$("framework").addEventListener("change", updateTemplates);
$("template").addEventListener("change", updateProvider);
$("provider").addEventListener("change", providerChanged);
$("config").addEventListener("input", invalidate);
$("import").addEventListener("change", async () => {
  try {
    const file = $("import").files[0];
    if (!file) return;
    if (file.size > 8192) throw Error("Configuration is too large");
    const config = JSON.parse(await file.text());
    if (!config || !["name,provider,provision,schema_version,template","model,name,provider,provision,schema_version,template"].includes(Object.keys(config).sort().join(",")) || config.schema_version !== 1 ||
        typeof config.name !== "string" || !/^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/.test(config.name) ||
        typeof config.provision !== "boolean" || ("model" in config && (config.provider !== "ollama" || typeof config.model !== "string" || !/^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$/.test(config.model)))) throw Error("Invalid configuration schema");
    const spec = templates.find(t => t.template === config.template);
    if (!spec || !spec.providers.includes(config.provider) || (config.provision && config.provider !== "mock")) throw Error("Unsupported configuration");
    $("name").value = config.name;
    $("framework").value = spec.framework; updateTemplates();
    $("template").value = config.template; updateProvider();
    $("provider").value = config.provider; providerChanged();
    $("provision").checked = config.provision;
    $("model").value = config.model || "";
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
  const portable = {...approvedPlan.config}; delete portable.interpreter_id;
  const url = URL.createObjectURL(new Blob([JSON.stringify({schema_version:1,...portable},null,2)],{type:"application/json"}));
  const link = document.createElement("a"); link.href = url; link.download = "aet-config.json"; link.click(); URL.revokeObjectURL(url);
});
$("cancel").addEventListener("click", async () => { try { render(await api("/api/cancel",{})); } catch (err) { error(err); } });
function render(job) {
  $("status").textContent = job.status === "idle" ? "No job started." : [job.status,job.cancel_requested ? "Cancellation requested" : "",job.destination,job.error].filter(Boolean).join(" · ");
  $("events").replaceChildren(...job.events.map(e => { const li=document.createElement("li");li.textContent=e.stage+": "+e.status;return li; }));
  $("cancel").disabled = job.status !== "running" || !!job.cancel_requested;
  $("review").disabled = job.status === "running";
}
async function poll() { try { render(await api("/api/job")); } catch (err) { error(err); } finally { setTimeout(poll,1000); } }
(async () => { try { const data = await api("/api/capabilities"); templates=data.templates; options("interpreter",data.interpreters.map(i=>({value:i.id,label:i.version+" · "+i.path}))); $("interpreter").value=data.default_interpreter; $("python-note").textContent=data.rejected_interpreters.length ? "Some local interpreters were rejected. Check your launch configuration." : "Select a trusted interpreter. Use --python or --discover-python when launching Studio to add more."; $("review").disabled=false; $("workspace").textContent="Destination workspace: "+data.workspace; options("framework",[...new Set(templates.map(t=>t.framework))].map(v=>({value:v,label:v}))); updateTemplates(); poll(); } catch(err) { error(err); $("review").disabled=true; } })();