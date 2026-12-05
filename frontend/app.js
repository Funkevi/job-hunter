import React, { useEffect, useMemo, useRef, useState, useCallback } from "react";
import { createRoot } from "react-dom/client";
import htm from "htm";

const html = htm.bind(React.createElement);

// ---------------- helpers ----------------
const api = async (path, opts = {}) => {
  const res = await fetch(path, {
    headers: opts.body && !(opts.body instanceof FormData) ? { "Content-Type": "application/json" } : {},
    ...opts,
    body: opts.body && !(opts.body instanceof FormData) ? JSON.stringify(opts.body) : opts.body,
  });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || res.statusText);
  return res.json();
};
const jobPath = (id) => `/api/jobs/${encodeURIComponent(id)}`;

function timeAgo(iso) {
  if (!iso) return "—";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 0) {
    const m = Math.round(-s / 60);
    return m < 60 ? `in ${m}m` : `in ${Math.round(m / 60)}h`;
  }
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
}

const CATEGORIES = ["AI / ML", "Software", "Data", "DevOps / Cloud", "QA / Testing"];
const LEVELS = ["Intern", "Fresher", "Junior", "Unspecified"];
const STATUSES = [
  ["new", "New"], ["saved", "Saved"], ["applied", "Applied"], ["interview", "Interview"],
  ["offer", "Offer"], ["rejected", "Rejected"], ["hidden", "Hidden"],
];
const SOURCES = ["Greenhouse", "Lever", "Ashby", "SmartRecruiters", "Workday", "RemoteOK", "Remotive",
  "WeWorkRemotely", "Himalayas", "Jobicy", "Adzuna", "JSearch"];

function scoreClass(s) {
  if (s == null) return "score none";
  if (s >= 70) return "score high";
  if (s >= 40) return "score mid";
  return "score low";
}

// ---------------- components ----------------
function Header({ stats, onRefresh, tab, setTab }) {
  const lf = stats?.last_fetch;
  return html`
    <header className="topbar">
      <div className="brand">🎯 Job Hunter</div>
      <nav className="tabs">
        ${[["jobs", "Jobs"], ["tracker", "Tracker"], ["skills", "My Skills"], ["sources", "Sources"]].map(
          ([k, label]) => html`<button key=${k} className=${tab === k ? "tab active" : "tab"} onClick=${() => setTab(k)}>${label}</button>`
        )}
      </nav>
      <div className="topstats">
        <span className="pill"><b>${stats?.total ?? 0}</b> jobs</span>
        <span className="pill new"><b>${stats?.unseen ?? 0}</b> unseen</span>
        <span className="pill"><b>${stats?.by_status?.applied ?? 0}</b> applied</span>
        <span className="muted small" title=${lf?.finished || ""}>
          ${stats?.fetching ? "Fetching jobs…" : `Updated ${timeAgo(lf?.finished)} · next ${timeAgo(stats?.next_fetch)}`}
        </span>
        <button className="btn primary" disabled=${stats?.fetching} onClick=${onRefresh}>
          ${stats?.fetching ? html`<span className="spinner"></span> Fetching` : "↻ Refresh now"}
        </button>
      </div>
    </header>`;
}

function Filters({ f, setF, stats }) {
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  return html`
    <aside className="filters">
      <input className="search" placeholder="Search title, company, skill…" value=${f.q} onChange=${set("q")} />
      <label>Role
        <select value=${f.category} onChange=${set("category")}>
          <option value="">All roles</option>
          ${CATEGORIES.map((c) => html`<option key=${c}>${c}</option>`)}
        </select>
      </label>
      <label>Location
        <select value=${f.region} onChange=${set("region")}>
          <option value="">India + Remote</option>
          <option value="India">India (${stats?.by_region?.India ?? 0})</option>
          <option value="Remote">Remote (${stats?.by_region?.Remote ?? 0})</option>
        </select>
      </label>
      <label>Level
        <select value=${f.level} onChange=${set("level")}>
          <option value="">All levels</option>
          ${LEVELS.map((l) => html`<option key=${l} value=${l}>${l} (${stats?.by_level?.[l] ?? 0})</option>`)}
        </select>
      </label>
      <label>Source
        <select value=${f.source} onChange=${set("source")}>
          <option value="">All sources</option>
          ${SOURCES.map((s) => html`<option key=${s} value=${s}>${s} (${stats?.by_source?.[s] ?? 0})</option>`)}
        </select>
      </label>
      <label>Status
        <select value=${f.status} onChange=${set("status")}>
          <option value="">All (except hidden)</option>
          ${STATUSES.map(([k, l]) => html`<option key=${k} value=${k}>${l}</option>`)}
        </select>
      </label>
      <label>Min match: <b>${f.min_match}%</b>
        <input type="range" min="0" max="100" step="10" value=${f.min_match} onChange=${set("min_match")} />
      </label>
      <label>Sort
        <select value=${f.sort} onChange=${set("sort")}>
          <option value="newest">Newest posted</option>
          <option value="match">Best match</option>
          <option value="found">Recently found</option>
          <option value="company">Company A–Z</option>
        </select>
      </label>
      <label className="check"><input type="checkbox" checked=${f.unseen} onChange=${set("unseen")} /> Unseen only</label>
      <button className="btn ghost" onClick=${() => setF(DEFAULT_FILTERS)}>Reset filters</button>
      ${stats?.top_skills?.length ? html`
        <div className="topskills">
          <div className="muted small">Most requested skills</div>
          ${stats.top_skills.slice(0, 15).map(([s, n]) => html`
            <button key=${s} className="chip clickable" onClick=${() => setF({ ...f, q: s })}>${s} <span className="muted">${n}</span></button>`)}
        </div>` : null}
    </aside>`;
}

function JobCard({ job, active, mySkills, onOpen }) {
  return html`
    <div className=${"card" + (active ? " active" : "") + (job.seen ? "" : " unseen")} onClick=${() => onOpen(job.id)}>
      <div className="card-top">
        <div>
          <div className="title">${!job.seen && html`<span className="newdot" title="New"></span>`}${job.title}</div>
          <div className="company">${job.company || "Unknown company"} · <span className="muted">${job.location}</span></div>
        </div>
        <div className=${scoreClass(job.match_score)} title="Skill match">${job.match_score == null ? "–" : job.match_score + "%"}</div>
      </div>
      <div className="chips">
        ${job.tech_stack.slice(0, 10).map((s) => html`<span key=${s} className=${"chip" + (mySkills.has(s.toLowerCase()) ? " have" : "")}>${s}</span>`)}
        ${job.tech_stack.length > 10 && html`<span className="chip muted">+${job.tech_stack.length - 10}</span>`}
      </div>
      <div className="meta">
        <span className="badge">${job.level}</span>
        <span className="badge region">${job.region}</span>
        ${job.categories.map((c) => html`<span key=${c} className="badge cat">${c}</span>`)}
        ${job.status !== "new" && html`<span className=${"badge st-" + job.status}>${job.status}</span>`}
        <span className="muted small right">${job.source} · ${timeAgo(job.posted_at || job.first_seen)}</span>
      </div>
    </div>`;
}

function JobDetail({ id, mySkills, onChanged, onClose }) {
  const [job, setJob] = useState(null);
  const [notes, setNotes] = useState("");
  useEffect(() => {
    setJob(null);
    api(`${jobPath(id)}/detail`).then((j) => { setJob(j); setNotes(j.notes || ""); onChanged(id, { seen: true }); });
  }, [id]);
  if (!job) return html`<section className="detail"><div className="muted">Loading…</div></section>`;
  const update = async (patch) => {
    await api(jobPath(id), { method: "PATCH", body: patch });
    setJob({ ...job, ...patch });
    onChanged(id, patch);
  };
  const missing = job.tech_stack.filter((s) => !mySkills.has(s.toLowerCase()));
  return html`
    <section className="detail">
      <button className="close" onClick=${onClose}>✕</button>
      <h2>${job.title}</h2>
      <div className="company big">${job.company} · <span className="muted">${job.location}</span></div>
      <div className="meta">
        <span className="badge">${job.level}</span><span className="badge region">${job.region}</span>
        ${job.categories.map((c) => html`<span key=${c} className="badge cat">${c}</span>`)}
        <span className="muted small">via ${job.source} · posted ${timeAgo(job.posted_at || job.first_seen)}</span>
      </div>
      <div className="actions">
        <a className="btn primary" href=${job.url} target="_blank" rel="noopener noreferrer"
           onClick=${() => job.status === "new" && update({ status: "saved" })}>Open & apply ↗</a>
        <select value=${job.status} onChange=${(e) => update({ status: e.target.value })}>
          ${STATUSES.map(([k, l]) => html`<option key=${k} value=${k}>${l}</option>`)}
        </select>
        ${job.status !== "applied" && html`<button className="btn" onClick=${() => update({ status: "applied" })}>✓ Mark applied</button>`}
        ${job.status !== "hidden" && html`<button className="btn ghost" onClick=${() => update({ status: "hidden" })}>Hide</button>`}
      </div>
      <h3>Tech stack ${job.match_score != null && html`<span className=${scoreClass(job.match_score)}>${job.match_score}% match</span>`}</h3>
      <div className="chips">
        ${job.tech_stack.length ? job.tech_stack.map((s) => html`<span key=${s} className=${"chip" + (mySkills.has(s.toLowerCase()) ? " have" : "")}>${s}</span>`)
          : html`<span className="muted">No specific technologies detected.</span>`}
      </div>
      ${missing.length > 0 && mySkills.size > 0 && html`<div className="muted small gap">Skills to brush up: ${missing.join(", ")}</div>`}
      <h3>Notes</h3>
      <textarea rows="3" placeholder="Referral, recruiter name, interview dates…" value=${notes}
        onChange=${(e) => setNotes(e.target.value)} onBlur=${() => notes !== (job.notes || "") && update({ notes })}></textarea>
      <h3>Description</h3>
      <div className="desc">${job.description || "No description available — open the job link."}</div>
    </section>`;
}

const DEFAULT_FILTERS = { q: "", category: "", region: "", level: "", source: "", status: "", min_match: 0, unseen: false, sort: "newest" };

function JobsTab({ stats, mySkills, reloadKey }) {
  const [f, setF] = useState(() => ({ ...DEFAULT_FILTERS, ...JSON.parse(localStorage.getItem("filters") || "{}") }));
  const [data, setData] = useState({ total: 0, jobs: [] });
  const [limit, setLimit] = useState(60);
  const [openId, setOpenId] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => { localStorage.setItem("filters", JSON.stringify(f)); setLimit(60); }, [f]);
  useEffect(() => {
    const t = setTimeout(() => {
      setLoading(true);
      const params = new URLSearchParams({ ...f, limit });
      api(`/api/jobs?${params}`).then(setData).finally(() => setLoading(false));
    }, 200);
    return () => clearTimeout(t);
  }, [f, limit, reloadKey]);

  const onChanged = useCallback((id, patch) => {
    setData((d) => ({ ...d, jobs: d.jobs.map((j) => (j.id === id ? { ...j, ...patch } : j)) }));
  }, []);

  const markAll = async () => { await api("/api/jobs/mark-all-seen", { method: "POST" }); setF({ ...f }); };

  return html`
    <div className=${"jobs-layout" + (openId ? " with-detail" : "")}>
      <${Filters} f=${f} setF=${setF} stats=${stats} />
      <main className="list">
        <div className="list-head">
          <span><b>${data.total}</b> jobs ${loading && html`<span className="spinner dark"></span>`}</span>
          <button className="btn ghost small" onClick=${markAll}>Mark all seen</button>
        </div>
        ${data.jobs.length === 0 && !loading && html`
          <div className="empty">
            ${stats?.fetching ? "Fetching jobs from all sources… this takes a minute or two on the first run."
              : stats?.total ? "No jobs match these filters." : "No jobs yet — click “Refresh now”."}
          </div>`}
        ${data.jobs.map((j) => html`<${JobCard} key=${j.id} job=${j} active=${j.id === openId} mySkills=${mySkills} onOpen=${setOpenId} />`)}
        ${data.jobs.length < data.total && html`<button className="btn more" onClick=${() => setLimit(limit + 60)}>Load more</button>`}
      </main>
      ${openId && html`<${JobDetail} id=${openId} mySkills=${mySkills} onChanged=${onChanged} onClose=${() => setOpenId(null)} />`}
    </div>`;
}

function TrackerTab({ mySkills, reloadKey }) {
  const cols = ["saved", "applied", "interview", "offer", "rejected"];
  const [byStatus, setBy] = useState({});
  const [openId, setOpenId] = useState(null);
  const load = () => Promise.all(cols.map((s) => api(`/api/jobs?status=${s}&limit=200&sort=found`)))
    .then((res) => setBy(Object.fromEntries(cols.map((c, i) => [c, res[i].jobs]))));
  useEffect(() => { load(); }, [reloadKey]);
  const move = async (id, status) => { await api(jobPath(id), { method: "PATCH", body: { status } }); load(); };
  return html`
    <div className=${"tracker-wrap" + (openId ? " with-detail" : "")}>
      <div className="tracker">
        ${cols.map((c) => html`
          <div key=${c} className="col">
            <div className=${"col-head st-" + c}>${c} <span>${byStatus[c]?.length ?? 0}</span></div>
            ${(byStatus[c] || []).map((j) => html`
              <div key=${j.id} className="mini" onClick=${() => setOpenId(j.id)}>
                <div className="title">${j.title}</div>
                <div className="muted small">${j.company} · ${j.region}</div>
                <select value=${j.status} onClick=${(e) => e.stopPropagation()} onChange=${(e) => move(j.id, e.target.value)}>
                  ${STATUSES.map(([k, l]) => html`<option key=${k} value=${k}>${l}</option>`)}
                </select>
              </div>`)}
            ${!byStatus[c]?.length && html`<div className="muted small pad">Nothing here yet</div>`}
          </div>`)}
      </div>
      ${openId && html`<${JobDetail} id=${openId} mySkills=${mySkills} onChanged=${() => load()} onClose=${() => setOpenId(null)} />`}
    </div>`;
}

function SkillsTab({ profile, setProfile }) {
  const [input, setInput] = useState("");
  const [msg, setMsg] = useState("");
  const fileRef = useRef();
  const skills = profile?.skills || [];
  // Always build on the latest list so quick successive clicks don't overwrite each other.
  const latest = useRef(skills);
  useEffect(() => { latest.current = skills; }, [profile]);
  const saveQueue = useRef(Promise.resolve());
  const update = (fn) => {
    latest.current = fn(latest.current);
    const list = latest.current;
    setProfile({ ...profile, skills: list });
    saveQueue.current = saveQueue.current.then(() => api("/api/profile", { method: "PUT", body: { skills: list } })).catch(() => {});
  };
  const save = (list) => update(() => list);
  const add = (s) => {
    s = s.trim();
    if (s) update((cur) => (cur.some((x) => x.toLowerCase() === s.toLowerCase()) ? cur : [...cur, s]));
    setInput("");
  };
  const removeSkill = (s) => update((cur) => cur.filter((x) => x.toLowerCase() !== s.toLowerCase()));
  const upload = async (e) => {
    const file = e.target.files[0]; if (!file) return;
    setMsg("Reading resume…");
    const fd = new FormData(); fd.append("file", file);
    try {
      const r = await api("/api/profile/resume", { method: "POST", body: fd });
      setProfile({ ...profile, skills: r.skills, resume_name: file.name });
      setMsg(`Found ${r.found.length} skills in ${file.name}. Remove any that don't apply.`);
    } catch (err) { setMsg("Error: " + err.message); }
    fileRef.current.value = "";
  };
  const grouped = useMemo(() => {
    const g = {};
    (profile?.all_skills || []).forEach((s) => { const c = profile.categories[s]; (g[c] = g[c] || []).push(s); });
    return g;
  }, [profile]);
  const mine = new Set(skills.map((s) => s.toLowerCase()));
  return html`
    <div className="page">
      <h2>My Skills</h2>
      <p className="muted">Each job's match % = how many of its required technologies you have. Upload your resume to auto-detect skills, then fine-tune below.</p>
      <div className="row">
        <input type="file" accept=".pdf,.docx,.txt" ref=${fileRef} onChange=${upload} />
        ${profile?.resume_name && html`<span className="muted small">Last resume: ${profile.resume_name}</span>`}
      </div>
      ${msg && html`<div className="notice">${msg}</div>`}
      <div className="row">
        <input list="allskills" placeholder="Add a skill (e.g. PyTorch)" value=${input}
          onChange=${(e) => setInput(e.target.value)} onKeyDown=${(e) => e.key === "Enter" && add(input)} />
        <datalist id="allskills">${(profile?.all_skills || []).map((s) => html`<option key=${s} value=${s} />`)}</datalist>
        <button className="btn primary" onClick=${() => add(input)}>Add</button>
        ${skills.length > 0 && html`<button className="btn ghost" onClick=${() => confirm("Remove all skills?") && save([])}>Clear all</button>`}
      </div>
      <h3>Your skills (${skills.length})</h3>
      <div className="chips">
        ${skills.length ? skills.map((s) => html`<span key=${s} className="chip have removable" onClick=${() => removeSkill(s)}>${s} ✕</span>`)
          : html`<span className="muted">No skills yet.</span>`}
      </div>
      <h3>Pick from the list</h3>
      ${Object.entries(grouped).map(([cat, list]) => html`
        <div key=${cat} className="skillgroup">
          <div className="muted small">${cat}</div>
          <div className="chips">
            ${list.map((s) => html`<span key=${s} className=${"chip clickable" + (mine.has(s.toLowerCase()) ? " have" : "")}
              onClick=${() => mine.has(s.toLowerCase()) ? removeSkill(s) : add(s)}>${s}</span>`)}
          </div>
        </div>`)}
    </div>`;
}

const KEY_SETUP = [
  {
    name: "Adzuna", what: "Thousands of Indian job listings (Naukri-style aggregator).",
    fields: [["ADZUNA_APP_ID", "App ID"], ["ADZUNA_APP_KEY", "App Key"]],
    steps: html`<a href="https://developer.adzuna.com/signup" target="_blank" rel="noreferrer">Sign up free at developer.adzuna.com</a>
      → open <b>Dashboard → API Access Details</b> → copy the <b>Application ID</b> and <b>Application Key</b>.`,
  },
  {
    name: "JSearch", what: "Google Jobs results — includes LinkedIn, Naukri, Indeed and Glassdoor postings. Free plan ≈ 200 requests/month, so it runs once a day.",
    fields: [["RAPIDAPI_KEY", "RapidAPI key"]],
    steps: html`<a href="https://rapidapi.com/letscrawl/api/jsearch" target="_blank" rel="noreferrer">Open JSearch on RapidAPI</a>
      → sign up → <b>Subscribe to Test</b> and pick the free <b>Basic</b> plan → copy <b>X-RapidAPI-Key</b> from the code snippet.`,
  },
];

function ApiKeys({ onSaved }) {
  const [keys, setKeys] = useState({});
  const [vals, setVals] = useState({});
  const [results, setResults] = useState({});
  const [busy, setBusy] = useState("");
  useEffect(() => { api("/api/keys").then(setKeys); }, []);
  const save = async (src) => {
    const body = Object.fromEntries(src.fields.map(([k]) => [k, vals[k] || null]));
    if (!Object.values(body).some(Boolean)) return;
    setBusy(src.name);
    try {
      const r = await api("/api/keys", { method: "PUT", body });
      setKeys(r.keys);
      setResults({ ...results, ...r.results });
      setVals(Object.fromEntries(Object.entries(vals).filter(([k]) => !(k in body))));
      onSaved();
    } catch (e) {
      setResults({ ...results, [src.name]: { ok: false, message: e.message } });
    } finally { setBusy(""); }
  };
  return html`
    <h3>API keys (optional, free)</h3>
    <p className="muted">These two sources add job-board listings from LinkedIn, Naukri, Indeed and others. Keys are saved only in your local <code>.env</code> file and tested as soon as you save.</p>
    ${KEY_SETUP.map((src) => {
      const set = src.fields.every(([k]) => keys[k]);
      const res = results[src.name];
      return html`
        <div key=${src.name} className="card keybox">
          <div className="card-top"><b>${src.name}</b>
            ${set ? html`<span className="ok">✓ set up</span>` : html`<span className="muted">not set up</span>`}</div>
          <div className="muted small">${src.what}</div>
          <div className="small gap">${src.steps}</div>
          <div className="row">
            ${src.fields.map(([k, label]) => html`
              <input key=${k} type="password" autoComplete="off" placeholder=${keys[k] ? `${label} (saved: ${keys[k]})` : label}
                value=${vals[k] || ""} onChange=${(e) => setVals({ ...vals, [k]: e.target.value })} />`)}
            <button className="btn primary" disabled=${busy === src.name} onClick=${() => save(src)}>
              ${busy === src.name ? "Testing…" : "Save & test"}</button>
          </div>
          ${res && html`<div className=${res.ok ? "ok small" : "warn small"}>${src.name}: ${res.message}${res.ok ? " — fetching jobs now." : ""}</div>`}
        </div>`;
    })}`;
}

function SourcesTab({ reloadKey }) {
  const [data, setData] = useState(null);
  const [form, setForm] = useState({ ats: "greenhouse", slug: "", name: "" });
  const load = () => api("/api/sources").then(setData);
  useEffect(() => { load(); }, [reloadKey]);
  if (!data) return html`<div className="page muted">Loading…</div>`;
  const add = async () => { if (!form.slug) return; await api("/api/companies", { method: "POST", body: form }); setForm({ ...form, slug: "", name: "" }); load(); };
  const remove = async (ats, slug) => { await api(`/api/companies/${ats}/${encodeURIComponent(slug)}`, { method: "DELETE" }); load(); };
  const hints = {
    greenhouse: "boards.greenhouse.io/<slug>", lever: "jobs.lever.co/<slug>",
    ashby: "jobs.ashbyhq.com/<slug>", smartrecruiters: "jobs.smartrecruiters.com/<slug>",
  };
  return html`
    <div className="page">
      <h2>Sources</h2>
      <table className="tbl">
        <thead><tr><th>Source</th><th>Status</th><th>Matched last run</th><th>New</th><th>Errors</th><th>Time</th></tr></thead>
        <tbody>
          ${data.sources.map((s) => html`
            <tr key=${s.name}>
              <td><b>${s.name}</b></td>
              <td>${s.enabled ? html`<span className="ok">enabled</span>` : html`<span className="muted">not set up — add a key below</span>`}</td>
              <td>${s.last?.fetched ?? "—"}</td><td>${s.last?.new ?? 0}</td>
              <td title=${(s.last?.errors || []).join("\n")}>${s.last?.error_count ? html`<span className="warn">${s.last.error_count}</span>` : "0"}</td>
              <td>${s.last?.seconds != null ? s.last.seconds + "s" : "—"}</td>
            </tr>`)}
        </tbody>
      </table>
      <${ApiKeys} onSaved=${load} />
      <h3>Company career pages</h3>
      <p className="muted">Add any company that hosts jobs on Greenhouse, Lever, Ashby or SmartRecruiters. The slug is in their careers URL, e.g. <code>${hints[form.ats]}</code>.</p>
      <div className="row">
        <select value=${form.ats} onChange=${(e) => setForm({ ...form, ats: e.target.value })}>
          ${Object.keys(hints).map((k) => html`<option key=${k} value=${k}>${k}</option>`)}
        </select>
        <input placeholder="slug" value=${form.slug} onChange=${(e) => setForm({ ...form, slug: e.target.value })} />
        <input placeholder="Company name" value=${form.name} onChange=${(e) => setForm({ ...form, name: e.target.value })} />
        <button className="btn primary" onClick=${add}>Add company</button>
      </div>
      ${Object.keys(hints).map((ats) => html`
        <div key=${ats} className="skillgroup">
          <div className="muted small">${ats} (${Object.keys(data.companies[ats] || {}).length})</div>
          <div className="chips">
            ${Object.entries(data.companies[ats] || {}).map(([slug, name]) => html`
              <span key=${slug} className="chip removable" title=${"slug: " + slug + " — click to remove"}
                onClick=${() => confirm(`Remove ${name}?`) && remove(ats, slug)}>${name} ✕</span>`)}
          </div>
        </div>`)}
      <div className="skillgroup">
        <div className="muted small">workday (${(data.companies.workday || []).length}) — edit backend/config/companies.json to change</div>
        <div className="chips">${(data.companies.workday || []).map((w) => html`<span key=${w.tenant} className="chip">${w.name}</span>`)}</div>
      </div>
    </div>`;
}

function App() {
  const [tab, setTab] = useState("jobs");
  const [stats, setStats] = useState(null);
  const [profile, setProfile] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);
  const wasFetching = useRef(false);

  const loadStats = () => api("/api/stats").then((s) => {
    setStats(s);
    if (wasFetching.current && !s.fetching) setReloadKey((k) => k + 1); // fetch finished → reload lists
    wasFetching.current = s.fetching;
  }).catch(() => {});

  useEffect(() => {
    loadStats();
    api("/api/profile").then(setProfile);
    const t = setInterval(loadStats, 5000);
    return () => clearInterval(t);
  }, []);
  useEffect(() => { loadStats(); }, [reloadKey]);

  const mySkills = useMemo(() => new Set((profile?.skills || []).map((s) => s.toLowerCase())), [profile]);
  const refresh = async () => { await api("/api/fetch", { method: "POST" }); wasFetching.current = true; loadStats(); };
  const updateProfile = (p) => { setProfile(p); setReloadKey((k) => k + 1); };

  return html`
    <${Header} stats=${stats} onRefresh=${refresh} tab=${tab} setTab=${setTab} />
    ${tab === "jobs" && html`<${JobsTab} stats=${stats} mySkills=${mySkills} reloadKey=${reloadKey} />`}
    ${tab === "tracker" && html`<${TrackerTab} mySkills=${mySkills} reloadKey=${reloadKey} />`}
    ${tab === "skills" && html`<${SkillsTab} profile=${profile} setProfile=${updateProfile} />`}
    ${tab === "sources" && html`<${SourcesTab} reloadKey=${reloadKey} />`}`;
}

createRoot(document.getElementById("root")).render(html`<${App} />`);
