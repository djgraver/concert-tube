(function () {
  const D = window.CONCERT_DATA;
  const SHOWS = D.shows;
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = (n) => Number(n).toLocaleString("en-AU");
  const fmtDate = (d) => new Date(d + "T12:00:00").toLocaleDateString("en-AU", { weekday: "short", day: "numeric", month: "short", year: "numeric" });

  $("ver").textContent = `v${D.meta.version} · data as of ${D.meta.data_as_of}${D.meta.refreshed_with_ytdlp ? " · yt-dlp refreshed" : ""}`;

  const COLS = [
    { k: "rank", t: "#", num: 1 },
    { k: "tier", t: "Tier", r: (s) => `<span class="tier ${s.tier}">${s.tier}</span>` },
    { k: "score", t: "Score", num: 1, r: (s) => `<span class="bar" style="width:${s.score * 0.3}px"></span>${s.score.toFixed(0)}` },
    { k: "act", t: "Act", cls: "act", r: (s) => esc(s.act) + (s.flag ? '<span class="flagdot" title="Flagged">!</span>' : "") },
    { k: "date", t: "Date", r: (s) => s.date },
    { k: "city", t: "City", r: (s) => `<span title="${esc(s.venue)}">${esc(s.city)}</span> <span class="muted vn">· ${esc(s.venue)}</span>` },
    { k: "crowd", t: "Crowd", num: 1, r: (s) => fmt(s.crowd) + (s.crowd_source.startsWith("est") ? '<span class="muted">*</span>' : "") },
    { k: "est_uploads", t: "Uploads", num: 1, r: (s) => s.measured ? `<b>${s.measured.count}</b>` : `${s.est_uploads}` },
    { k: "full_show", t: "Full show", r: (s) => `<span class="pill ${s.full_show.startsWith("found") ? "found" : s.full_show.startsWith("poss") ? "possible" : ""}">${s.full_show.startsWith("poss") ? "possible" : s.full_show}</span>` },
    { k: "song_coverage_pct", t: "Songs", num: 1, r: (s) => s.song_coverage_pct + "%" },
    { k: "angles_per_song", t: "Angles", num: 1 },
    { k: "audio_signal", t: "Audio", num: 1, cls: "opt" },
    { k: "video_signal", t: "Video", num: 1, cls: "opt" },
    { k: "potential_score", t: "Prior", num: 1, cls: "opt", r: (s) => `<span class="muted">${s.potential_score.toFixed(0)}</span>` },
  ];

  const state = { q: "", year: new Set(), tier: new Set(), origin: new Set(), venue: new Set(), city: "", act: "", min: 0,
    full: false, k4: false, audio: false, best: false, hideFlag: false, hideRecent: false, sort: "score", dir: -1, sel: null };

  function chips(el, values, set, label = (v) => v) {
    el.innerHTML = values.map((v) => `<span class="chip" data-v="${esc(v)}">${esc(label(v))}</span>`).join("");
    el.onclick = (e) => {
      const c = e.target.closest(".chip"); if (!c) return;
      const v = isNaN(c.dataset.v) ? c.dataset.v : Number(c.dataset.v);
      set.has(v) ? set.delete(v) : set.add(v); c.classList.toggle("on"); render();
    };
  }
  const uniq = (k) => [...new Set(SHOWS.map((s) => s[k]))].sort();
  chips($("fYear"), uniq("year"), state.year);
  chips($("fTier"), ["A", "B", "C", "D"], state.tier);
  chips($("fOrigin"), uniq("origin"), state.origin);
  chips($("fVenue"), uniq("venue_type"), state.venue);
  for (const c of uniq("city")) $("fCity").insertAdjacentHTML("beforeend", `<option>${esc(c)}</option>`);
  for (const a of uniq("act")) $("fAct").insertAdjacentHTML("beforeend", `<option>${esc(a)}</option>`);

  $("thead").innerHTML = COLS.map((c) => `<th data-k="${c.k}" class="${c.num ? "num " : ""}${c.cls === "opt" ? "opt" : ""}">${c.t}</th>`).join("");
  $("thead").onclick = (e) => {
    const th = e.target.closest("th"); if (!th) return;
    const k = th.dataset.k;
    if (state.sort === k) state.dir *= -1; else { state.sort = k; state.dir = ["act", "city", "venue", "date", "tier", "full_show", "confidence", "rank"].includes(k) ? 1 : -1; }
    render();
  };

  const bind = (id, key, ev = "input", get = (el) => el.value) => $(id).addEventListener(ev, (e) => { state[key] = get(e.target); render(); });
  bind("q", "q");
  bind("fCity", "city", "change");
  bind("fAct", "act", "change");
  bind("fMin", "min", "input", (el) => { $("fMinV").textContent = el.value; return Number(el.value); });
  for (const [id, key] of [["fFull", "full"], ["f4k", "k4"], ["fAudio", "audio"], ["fBest", "best"], ["fFlag", "hideFlag"], ["fRecent", "hideRecent"]])
    bind(id, key, "change", (el) => el.checked);
  $("reset").onclick = () => { location.hash = ""; location.reload(); };

  function filtered() {
    const q = state.q.trim().toLowerCase();
    let rows = SHOWS.filter((s) => {
      if (q && !`${s.act} ${s.city} ${s.venue} ${s.tour} ${s.date} ${s.note}`.toLowerCase().includes(q)) return false;
      if (state.year.size && !state.year.has(s.year)) return false;
      if (state.tier.size && !state.tier.has(s.tier)) return false;
      if (state.origin.size && !state.origin.has(s.origin)) return false;
      if (state.venue.size && !state.venue.has(s.venue_type)) return false;
      if (state.city && s.city !== state.city) return false;
      if (state.act && s.act !== state.act) return false;
      if (s.score < state.min) return false;
      if (state.full && !s.full_show.startsWith("found")) return false;
      if (state.k4 && !s.has_4k_mention) return false;
      if (state.audio && !s.official_audio) return false;
      if (state.hideFlag && s.flag) return false;
      if (state.hideRecent && s.days_since_show < 30) return false;
      return true;
    });
    if (state.best) {
      const best = {};
      for (const s of rows) { const t = s.act + "|" + s.tour; if (!best[t] || s.score > best[t].score) best[t] = s; }
      rows = Object.values(best);
    }
    const k = state.sort, dir = state.dir;
    rows.sort((a, b) => (a[k] > b[k] ? 1 : a[k] < b[k] ? -1 : b.score - a.score) * dir);
    return rows;
  }

  let current = [];
  function render() {
    current = filtered();
    document.querySelectorAll("thead th").forEach((th) => {
      th.classList.toggle("sorted", th.dataset.k === state.sort);
      const c = COLS.find((c) => c.k === th.dataset.k);
      th.textContent = c.t + (th.dataset.k === state.sort ? (state.dir > 0 ? " ▲" : " ▼") : "");
    });
    const acts = new Set(current.map((s) => s.act)).size;
    const tiers = { A: 0, B: 0, C: 0, D: 0 }; current.forEach((s) => tiers[s.tier]++);
    $("stats").innerHTML = [
      [current.length, "shows"], [acts, "acts"], [tiers.A, "tier A"], [tiers.B, "tier B"],
      [current.filter((s) => s.full_show.startsWith("found")).length, "full show found"],
      [fmt(current.reduce((n, s) => n + (s.measured ? s.measured.count : s.est_uploads), 0)), "est. uploads total"],
    ].map(([v, l]) => `<div class="stat"><b>${v}</b><span>${l}</span></div>`).join("");
    $("tbody").innerHTML = current.length ? current.map((s) =>
      `<tr data-id="${s.id}" class="${s.id === state.sel ? "sel" : ""}">` +
      COLS.map((c) => `<td class="${c.num ? "num " : ""}${c.cls || ""}">${c.r ? c.r(s) : esc(s[c.k])}</td>`).join("") + "</tr>"
    ).join("") : `<tr><td colspan="${COLS.length}" class="empty">No shows match these filters.</td></tr>`;
  }

  $("tbody").onclick = (e) => {
    const tr = e.target.closest("tr[data-id]"); if (!tr) return;
    state.sel = tr.dataset.id; location.hash = state.sel; showDetail(state.sel); render();
  };
  document.addEventListener("keydown", (e) => {
    if (!["ArrowDown", "ArrowUp"].includes(e.key) || document.activeElement.tagName === "INPUT" && document.activeElement.type !== "checkbox") return;
    const i = current.findIndex((s) => s.id === state.sel);
    const n = current[Math.max(0, Math.min(current.length - 1, i + (e.key === "ArrowDown" ? 1 : -1)))];
    if (n) { e.preventDefault(); state.sel = n.id; location.hash = n.id; showDetail(n.id); render();
      document.querySelector(`tr[data-id="${n.id}"]`)?.scrollIntoView({ block: "nearest" }); }
  });

  function showDetail(id) {
    const s = SHOWS.find((x) => x.id === id); if (!s) return;
    const sameTour = SHOWS.filter((x) => x.act === s.act && x.tour === s.tour).sort((a, b) => a.date.localeCompare(b.date));
    const ev = s.evidence_videos;
    const yq = encodeURIComponent(`${s.act} ${s.city} ${s.date.slice(0, 4)}`);
    $("detail").innerHTML = `
      <h2>${esc(s.act)}</h2>
      <div class="when">${fmtDate(s.date)} · ${esc(s.venue)}, ${esc(s.city)}<br>${esc(s.tour)}</div>
      <div><span class="scorebig">${s.score.toFixed(0)}</span> <span class="tier ${s.tier}">${s.tier}</span>
        <span class="muted"> rank ${s.rank} of ${SHOWS.length} · confidence ${s.confidence}</span></div>
      ${s.flag ? `<div class="flagbox">${esc(s.flag)}</div>` : ""}
      ${s.note ? `<div class="note">${esc(s.note)}</div>` : ""}
      <div class="kv">
        <div>Crowd</div><div>${fmt(s.crowd)} <span class="muted">(${esc(s.crowd_source)})</span></div>
        <div>Venue type</div><div>${s.venue_type}${s.nights_in_city > 1 ? ` · ${s.nights_in_city} nights in this city` : ""}</div>
        <div>Est. fan uploads</div><div>${s.measured ? `<b>${s.measured.count} measured</b> (${s.measured.full_show_candidates} over 45 min, ${s.measured.channels} channels)` : `${s.est_uploads} <span class="muted">(range ${s.est_uploads_low} to ${s.est_uploads_high})</span>`}</div>
        <div>Full-show upload</div><div>${esc(s.full_show)}</div>
        <div>Song coverage</div><div>${s.song_coverage_pct}% of ~${s.songs_in_set} songs</div>
        <div>Angles per song</div><div>${s.angles_per_song}</div>
        <div>Audio signal</div><div>${s.audio_signal}/10${s.official_audio ? ` · ${esc(s.official_audio)}` : ""}</div>
        <div>Video signal</div><div>${s.video_signal}/10${s.has_4k_mention ? " · 4K upload seen" : ""}</div>
        <div>Fan multicam exists</div><div>${s.fan_multicam_exists ? "Yes, someone has already cut one" : "None seen"}${s.curated_playlist ? " · curated playlist" : ""}</div>
        <div>Prior (potential) score</div><div>${s.potential_score.toFixed(0)} <span class="muted">(before any search evidence)</span></div>
      </div>
      <h4>How this was estimated</h4><div>${esc(s.how_estimated)}</div>
      <h4>Videos seen (${ev.length})</h4><div class="muted" style="font-size:12px">"uploader X" marks clips that look like the same person's channel.</div>
      ${ev.length ? `<ul>${ev.map((v) => `<li><a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(v.title)}</a> <span class="pill">${v.kind}</span>${v.match === "city" ? ' <span class="muted">city match only</span>' : ""}</li>`).join("")}</ul>` : '<div class="muted">None surfaced in the one search run for this tour.</div>'}
      <p><a href="https://www.youtube.com/results?search_query=${yq}" target="_blank" rel="noopener">Search YouTube for this show ↗</a> ·
         <a href="https://www.setlist.fm/search?query=${encodeURIComponent(s.act + " " + s.city + " " + s.date.slice(0, 4))}" target="_blank" rel="noopener">setlist.fm ↗</a></p>
      <h4>Refresh with yt-dlp</h4>
      <code>python3 tools/refresh_youtube.py --act "${esc(s.act)}"</code>
      <h4>Other nights on this tour</h4>
      <ul>${sameTour.map((x) => `<li>${x.id === s.id ? "<b>" : ""}<a href="#${x.id}" data-jump="${x.id}">${x.date} ${esc(x.city)}</a> · ${x.score.toFixed(0)} ${x.tier}${x.id === s.id ? "</b>" : ""}</li>`).join("")}</ul>`;
    $("detail").querySelectorAll("[data-jump]").forEach((a) => a.onclick = (e) => { e.preventDefault(); state.sel = a.dataset.jump; location.hash = state.sel; showDetail(state.sel); render(); });
  }

  function dialog(html) { $("dlgBody").innerHTML = html; $("dlg").showModal(); }
  $("btnMethod").onclick = () => dialog(`<h2>How scoring works</h2><pre>${esc(D.meta.method)}</pre>
    <h3>Sources</h3><ul>${D.meta.sources.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
    <p class="muted">YouTube itself could not be reached when v1 was built, so upload counts are modelled from crowd size, venue and how much each fanbase films, then nudged by what one paced web search per tour surfaced. Run <code>tools/refresh_youtube.py</code> to replace the estimates with real counts.</p>`);
  $("btnExcl").onclick = () => dialog(`<h2>Exclusions</h2><ul>${D.meta.excluded.map((x) => `<li><b>${esc(x.act)}</b>: ${esc(x.reason)}</li>`).join("")}</ul>
    <p class="muted">Flagged acts stay in the data with a red ! and can be hidden with the "Flagged acts" filter.</p>`);
  $("btnCsv").onclick = () => {
    const cols = ["rank", "tier", "score", "potential_score", "act", "date", "city", "venue", "venue_type", "crowd", "est_uploads", "full_show", "song_coverage_pct", "angles_per_song", "audio_signal", "video_signal", "confidence", "tour", "note", "flag"];
    const q = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const csv = [cols.join(","), ...current.map((s) => cols.map((c) => q(s[c])).join(","))].join("\n");
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    a.download = "concert-tube-view.csv"; a.click();
  };

  render();
  const h = location.hash.slice(1);
  if (h && SHOWS.some((s) => s.id === h)) { state.sel = h; showDetail(h); render(); }
})();
