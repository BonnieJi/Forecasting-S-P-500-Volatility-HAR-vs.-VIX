const pct = (x) => (x === null || x === undefined ? "n/a" : `${(x * 100).toFixed(2)}%`);

function card(row) {
  const sideClass = row.direction < 0 ? "side short" : "side";
  const evidence = (row.evidence || []).map((q) => `<blockquote>${q}</blockquote>`).join("");
  const blockers = (row.blockers || []).join("; ");
  return `<article class="card">
    <div class="row"><div class="ticker">${row.ticker}</div><div class="${sideClass}">${row.side}</div></div>
    <dl>
      <dt>Event</dt><dd>${row.event_ticker} · ${row.event_type} · hop ${row.hop}</dd>
      <dt>Why linked</dt><dd>${row.why}</dd>
      <dt>Expected abnormal</dt><dd>${pct(row.expected_abnormal)}</dd>
      <dt>Already moved</dt><dd>${pct(row.realized_abnormal)}</dd>
      <dt>Confidence</dt><dd>${row.confidence}</dd>
      <dt>Cost</dt><dd>${row.cost_bps} bp</dd>
      <dt>Entry</dt><dd>${row.entry || "n/a"}</dd>
      <dt>Exit</dt><dd>${row.exit}</dd>
      <dt>Invalidation</dt><dd>${row.invalidate}</dd>
      ${blockers ? `<dt>Blocked because</dt><dd>${blockers}</dd>` : ""}
      <dt>Source</dt><dd><a href="${row.source}">${row.accepted_at}</a></dd>
    </dl>
    ${evidence}
  </article>`;
}

async function load() {
  const res = await fetch("../out/latest.json");
  const data = await res.json();
  const study = data.study || {};
  document.getElementById("meta").textContent =
    `${data.events.length} events in the last ${data.lookback_days} days. ` +
    `Earnings study n=${study.n || 0}, median absolute 5-day abnormal move ${pct(study.median_abs_abnormal)}. ` +
    `Generated ${data.generated_at}.`;
  const live = data.candidates.filter((r) => r.tradable);
  const blocked = data.candidates.filter((r) => !r.tradable);
  document.getElementById("live").innerHTML = live.length ? live.map(card).join("") : `<p class="empty">No name cleared the risk checks.</p>`;
  document.getElementById("blocked").innerHTML = blocked.length ? blocked.slice(0, 20).map(card).join("") : `<p class="empty">None.</p>`;
  document.getElementById("events").innerHTML = data.events.map((e) => `<article class="card">
    <div class="row"><div class="ticker">${e.ticker}</div><div>${e.event_type}</div></div>
    <p class="note">${e.tone} tone · ${e.novelty} · ${e.extractor} · ${e.accepted_at}</p>
    ${(e.evidence || []).map((q) => `<blockquote>${q}</blockquote>`).join("")}
  </article>`).join("") || `<p class="empty">No structured events in this window.</p>`;
}

async function loadModel() {
  const res = await fetch("../out/method_a.json");
  if (!res.ok) {
    document.getElementById("model-note").textContent = "No Method A fit yet. Run python run.py model.";
    return;
  }
  const data = await res.json();
  const full = data.full_sample || {};
  const test = data.test_forecast || {};
  document.getElementById("model-note").textContent =
    `${full.n || 0} earnings events. Target: ${data.target}. ` +
    `In-sample R² ${(full.r2 || 0).toFixed(3)}. ` +
    `Later-period forecast correlation ${test.corr == null ? "n/a" : test.corr.toFixed(2)}, ` +
    `RMSE ${pct(test.rmse)} versus ${pct(test.rmse_baseline)} for the training-mean forecast.`;
  const rows = (full.coefficients || []).map((c) => `<tr>
    <td>${c.name}</td>
    <td>${c.coef.toFixed(4)}</td>
    <td>${c.se == null ? "n/a" : c.se.toFixed(4)}</td>
    <td>${c.t == null ? "n/a" : c.t.toFixed(2)}</td>
  </tr>`).join("");
  document.getElementById("model").innerHTML = `<div class="table-wrap"><table>
    <thead><tr><th>Feature</th><th>Coefficient</th><th>Clustered SE</th><th>t</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>`;
}

async function loadCompare() {
  const res = await fetch("../out/compare.json");
  if (!res.ok) {
    document.getElementById("compare-note").textContent = "No comparison yet. Run python run.py compare.";
    return;
  }
  const data = await res.json();
  const base = data.always_long.metrics;
  document.getElementById("compare-note").textContent =
    `${data.n_decisions} decisions after a ${data.warmup_events}-event warm-up. ` +
    `Same events: ${data.same_events ? "yes" : "no"}. ` +
    `Always-long reference net return ${pct(base.net_return)}, Sharpe ${base.sharpe == null ? "n/a" : base.sharpe.toFixed(2)}. ` +
    `Median 5% of dollar volume is $${Math.round(data.median_capacity_5pct_adv).toLocaleString()}; each trade is capped at $100,000.`;
  const names = ["rule", "regression", "bayes", "ml"];
  const rows = names.map((name) => {
    const m = data.strategies[name].metrics;
    const s = data.strategies[name];
    return `<tr>
      <td>${name}</td>
      <td>${pct(m.net_return)}</td>
      <td>${m.sharpe == null ? "n/a" : m.sharpe.toFixed(2)}</td>
      <td>${pct(m.max_drawdown)}</td>
      <td>${m.turnover.toFixed(1)}</td>
      <td>${m.brier == null ? "n/a" : m.brier.toFixed(3)}</td>
      <td>${s.long_trades} / ${s.short_trades}</td>
      <td>${m.trades}</td>
    </tr>`;
  }).join("");
  document.getElementById("compare").innerHTML = `<div class="table-wrap"><table>
    <thead><tr><th>Strategy</th><th>Net return</th><th>Sharpe</th><th>Drawdown</th><th>Turnover</th><th>Brier</th><th>Long / short</th><th>Trades</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>`;
}

load().catch((err) => {
  document.getElementById("meta").textContent = `Could not load the scan: ${err}`;
});
loadModel().catch((err) => {
  document.getElementById("model-note").textContent = `Could not load the regression: ${err}`;
});
loadCompare().catch((err) => {
  document.getElementById("compare-note").textContent = `Could not load the comparison: ${err}`;
});
