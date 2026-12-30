const $ = (id) => document.getElementById(id),
  fmt = (n) => n.toLocaleString("en-GB"),
  money = (n) =>
    n == null
      ? "–"
      : (n / 100).toLocaleString("en-GB", {
          style: "currency",
          currency: "GBP",
          minimumFractionDigits: n % 100 ? 2 : 0,
        }),
  date = (s, month = false) =>
    new Date(s + "T12:00Z").toLocaleDateString("en-GB", {
      timeZone: "UTC",
      month: month ? "long" : "short",
      day: month ? undefined : "numeric",
      year: month ? "numeric" : undefined,
    });
const uniq = (values) => [...new Set(values)].sort(),
  options = (values, label, format = (x) => x) =>
    '<option value="">' +
    label +
    "</option>" +
    values
      .map((v) => '<option value="' + v + '">' + format(v) + "</option>")
      .join("");
const sum = (rows, key) => rows.reduce((total, r) => total + (r[key] || 0), 0);
const card = (k, v, note) =>
  '<article class="metric">' +
  k +
  "<strong>" +
  v +
  "</strong><p>" +
  note +
  "</p></article>";
const table = (heads, rows) =>
  '<div class="scroll"><table><thead><tr>' +
  heads.map((x) => "<th>" + x + "</th>").join("") +
  "</tr></thead><tbody>" +
  rows
    .map(
      (row) => "<tr>" + row.map((x) => "<td>" + x + "</td>").join("") + "</tr>",
    )
    .join("") +
  "</tbody></table></div>";
const badge = (value, style) =>
  '<span class="pill ' + style + '">' + value + "</span>";
let tab = "overview",
  page = 0,
  download = [],
  state = "",
  query = "";
const months = uniq(data.jobs.map((r) => r.pickup.slice(0, 7)));
$("period").innerHTML = options(months, "All months", (s) =>
  date(s + "-01", true),
);
$("zone").innerHTML = options(uniq(data.jobs.map((r) => r.zone)), "All zones");
$("van").innerHTML = options(
  uniq(data.jobs.map((r) => r.van)),
  "All van classes",
);
const filter = () =>
  data.jobs.filter(
    (j) =>
      j.pickup.startsWith($("period").value) &&
      ["zone", "van"].every((k) => !$(k).value || j[k] === $(k).value),
  );
const jobsCSV = (rows) => [
  [
    "Booking",
    "Pickup",
    "Zone",
    "Van",
    "State",
    "Quote GBP",
    "Invoiced GBP",
    "Received GBP",
    "Applied GBP",
    "Outstanding GBP",
    "Receipt count",
  ],
  ...rows.map((j) => [
    j.id,
    j.pickup,
    j.zone,
    j.van,
    j.state,
    ...["quote", "charge", "paid", "applied", "balance"].map((k) =>
      j[k] == null ? "" : (j[k] / 100).toFixed(2),
    ),
    j.parts,
  ]),
];
function overview(rows) {
  download = jobsCSV(rows);
  const billed = sum(rows, "charge"),
    paid = sum(rows, "applied"),
    due = sum(rows, "balance"),
    unbilled = rows.filter((j) => j.state === "Unbilled").length;
  const group = (k, v) => rows.filter((j) => j[k] === v);
  const weeks = uniq(rows.map((j) => j.week)).map((w) => {
    let jobs = group("week", w);
    return {
      w,
      total: sum(jobs, "charge"),
      applied: sum(jobs, "applied"),
      start: jobs.at(-1).pickup,
      end: jobs[0].pickup,
    };
  });
  const peak = Math.max(1, ...weeks.map((r) => r.total));
  const zones = uniq(rows.map((j) => j.zone))
    .map((z) => [z, sum(group("zone", z), "balance")])
    .sort((a, b) => b[1] - a[1]);
  const naive = rows.reduce(
    (n, j) => n + (j.charge || 0) * Math.max(j.parts, 1),
    0,
  );
  $("content").innerHTML = `<div class="cards">
 ${card("Bookings", fmt(rows.length), fmt(rows.filter((j) => j.status === "Completed").length) + " completed")}
 ${card("Invoiced", money(billed), unbilled + " completed without invoice")}
 ${card("Applied payments", money(paid), billed ? ((100 * paid) / billed).toFixed(1) + "% of invoiced value" : "No invoices")}
 ${card("Outstanding", money(due), rows.filter((j) => j.balance > 0).length + " open invoices")}</div>
 <div class="split"><article><h2>Weekly billing</h2><p>Grouped by pickup week, starting Monday</p>
 <div class="legend"><span>Applied payments</span><span>Outstanding</span></div>
 <div class="chart">${weeks.map((r, i) => `<div class="col" tabindex="0" data-index="${i}" aria-label="${date(r.w)}, invoiced ${money(r.total)}, applied ${money(r.applied)}"><span>${r.total >= 100000 ? "£" + (r.total / 100000).toFixed(1) + "k" : money(r.total)}</span><div class="bar" style="height:${(r.total / peak) * 82}%"><i style="height:${r.total ? (100 * r.applied) / r.total : 0}%"></i></div><label>${date(r.w)}</label></div>`).join("")}</div>
 <p id="tip" aria-live="polite">Hover or focus a week to inspect its invoices.</p></article>
 <article><h2>Outstanding by zone</h2><p>Select a pickup zone to see open invoices.</p>
 ${zones.map(([z, v]) => `<button class="zone" data-zone="${z}"><span class="row"><span>${z} ↗</span><span>${money(v)}</span></span><span class="track"><i style="width:${(100 * v) / Math.max(1, zones[0][1])}%"></i></span></button>`).join("")}</article></div>
 <article class="callout row"><div><small>Data check &nbsp; / &nbsp; Split payments</small><h2>${money(naive - billed)} in potential double counting</h2>
 <p>Joining invoices directly to receipts would show ${money(naive)} billed. Grouping receipts by booking first gives ${money(billed)}. This is a simulated reporting error.</p></div><button id="split">View split payments ↗</button></article>
 <article><h2>Cash reconciliation</h2><p>Receipts include deposits on scheduled jobs. Outstanding balances exclude jobs without invoices.</p>
 ${table(["All receipts", "Applied to invoices", "Unapplied cash", "Outstanding", "Billed"], [[sum(rows, "paid"), paid, sum(rows, "unapplied"), due, billed].map(money)])}</article>`;
  document.querySelectorAll(".col").forEach((c) => {
    const r = weeks[c.dataset.index];
    c.onmouseenter = c.onfocus = () =>
      ($("tip").textContent =
        date(r.start) +
        " – " +
        date(r.end) +
        " · " +
        money(r.total) +
        " invoiced · " +
        money(r.total - r.applied) +
        " outstanding");
  });
  document.querySelectorAll(".zone").forEach(
    (b) =>
      (b.onclick = () => {
        $("zone").value = b.dataset.zone;
        go("ledger", "Open invoices");
      }),
  );
  $("split").onclick = () => go("ledger", "Split payments");
}
function ledger(rows) {
  $("content").innerHTML =
    `<article><div class="row"><h2>Booking details</h2><div class="row fields"><input id="search" aria-label="Find booking" placeholder="Find booking ID" type="search"><select id="state" aria-label="Payment status">${options(["Open invoices", "Split payments", ...uniq(data.jobs.map((j) => j.state))], "All states")}</select></div></div><p>Amounts are in GBP. A dash means there is no invoice.</p><div id="grid"></div><div class="row"><p id="range" aria-live="polite"></p><div><button id="prev">Previous</button> <button id="next">Next</button></div></div></article>`;
  $("state").value = state;
  $("search").value = query;
  function refresh() {
    let filtered = rows.filter(
      (j) =>
        (!state ||
          state === j.state ||
          (state === "Open invoices" && j.balance > 0) ||
          (state === "Split payments" && j.parts > 1)) &&
        j.id.includes(query.trim().toUpperCase()),
    );
    download = jobsCSV(filtered);
    const start = page * 12,
      shown = filtered.slice(start, start + 12);
    $("grid").innerHTML = shown.length
      ? table(
          [
            "Booking",
            "Pickup",
            "Zone",
            "Van",
            "State",
            "Quote",
            "Invoiced",
            "Received",
            "Receipts",
            "Due",
          ],
          shown.map((j) => [
            j.id,
            date(j.pickup),
            j.zone,
            j.van,
            badge(
              j.state,
              j.state === "Settled"
                ? "good"
                : j.balance || ["Unbilled", "Overpaid"].includes(j.state)
                  ? "bad"
                  : "",
            ),
            money(j.quote),
            money(j.charge),
            money(j.paid),
            j.parts,
            money(j.balance),
          ]),
        )
      : "<p>No matches. Try another ID or reset the filters.</p>";
    $("range").textContent = filtered.length
      ? start +
        1 +
        "–" +
        (start + shown.length) +
        " of " +
        fmt(filtered.length) +
        " · " +
        money(sum(filtered, "balance")) +
        " due"
      : "0 bookings";
    $("prev").disabled = page === 0;
    $("next").disabled = start + 12 >= filtered.length;
  }
  $("prev").onclick = () => {
    page--;
    refresh();
  };
  $("next").onclick = () => {
    page++;
    refresh();
  };
  $("state").onchange = (e) => {
    state = e.target.value;
    page = 0;
    refresh();
  };
  $("search").oninput = (e) => {
    query = e.target.value;
    page = 0;
    refresh();
  };
  refresh();
}
function quality() {
  const f = data.feeds,
    a = data.audit,
    denied = a.filter((e) => e.outcome === "Rejected").length;
  const log = a.map((e) => [e.feed + ".csv", e.line, e.outcome, e.reason]);
  download = [["Feed", "Line", "Outcome", "Reason"], ...log];
  $("content").innerHTML =
    `<div class="cards">${card("Source rows", fmt(sum(f, "received")), "Three CSV files")}${card("Accepted", fmt(sum(f, "accepted")), fmt(sum(f, "normalised")) + " normalised")}${card("Duplicates", a.length - denied, "Repeated rows skipped")}${card("Rejected", denied, "Excluded from reports")}</div>
 <article><h2>Import audit</h2><p>All source rows, independent of dashboard filters. Line numbers include the header.</p>
 ${table(
   ["File", "Received", "Accepted", "Normalised", "Excluded"],
   f.map((e) => [
     e.feed + ".csv",
     e.received,
     e.accepted,
     e.normalised,
     e.received - e.accepted,
   ]),
 )}
 <h2>Excluded rows</h2>${table(
   ["File", "Line", "Outcome", "Reason"],
   log.map(([name, line, k, why]) => [
     name,
     line,
     badge(k, k === "Rejected" ? "bad" : ""),
     why,
   ]),
 )}</article>`;
}
function render() {
  const rows = filter(),
    q = tab === "quality";
  $("filters").hidden = q;
  $("count").textContent = fmt(rows.length) + " bookings";
  $("title").textContent = {
    overview: "Booking overview",
    ledger: "Booking ledger",
    quality: "Data quality",
  }[tab];
  $("kicker").textContent = q
    ? "Full import · Three feeds"
    : rows.length
      ? "London · " +
        date(rows.at(-1).pickup) +
        " – " +
        date(rows[0].pickup) +
        " " +
        rows[0].pickup.slice(0, 4)
      : "London · no matching pickups";
  document
    .querySelectorAll("[data-tab]")
    .forEach((b) => b.setAttribute("aria-pressed", b.dataset.tab === tab));
  ({ overview, ledger, quality })[tab](rows);
}
function go(name, mode = "") {
  page = 0;
  tab = name;
  state = mode;
  query = "";
  render();
  window.scrollTo(0, 0);
}
document
  .querySelectorAll("[data-tab]")
  .forEach((b) => (b.onclick = () => go(b.dataset.tab)));
for (const id of ["period", "zone", "van"])
  $(id).onchange = () => {
    page = 0;
    render();
  };
$("clear").onclick = () => {
  for (const id of ["period", "zone", "van"]) $(id).value = "";
  go(tab);
};
$("export").onclick = () => {
  const csv = download
    .map((row) =>
      row.map((x) => '"' + String(x).replaceAll('"', '""') + '"').join(","),
    )
    .join("\r\n");
  const a = document.createElement("a");
  a.download = "dispatch-" + tab + ".csv";
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
render();
