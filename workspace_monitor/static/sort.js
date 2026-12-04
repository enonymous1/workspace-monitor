/* Default table sorting: every table is sortable by clicking a
   column header, unless the table carries data-no-sort (the
   attendance records table, which already sorts server-side
   through its Sort dropdown, and the schedule month grid,
   which is a calendar) or the header cell carries
   data-no-sort (button and color-picker columns, which hold
   no data). Click cycles ascending, descending, then back to
   the page's original order. Empty values always sort last.
   A cell's data-sort attribute, when present, is the sort key
   (the Users Last login column stores the raw ISO time
   there); otherwise the visible text is the key. Numbers
   sort numerically (currency and commas stripped), ISO dates
   sort as text (which is chronological for zero-padded ISO
   dates), everything else sorts as case-insensitive text
   with natural number ordering. Sorting only reorders rows
   in the DOM, so it works the same on the live app and on
   the frozen Pages demo, and the frozen filter scripts
   (which re-query the rows on each change) keep working on
   the sorted rows. */
(function () {
  function keyOf(cell) {
    if (!cell) return "";
    var attr = cell.getAttribute("data-sort");
    if (attr !== null) return attr.trim();
    return cell.textContent.replace(/\s+/g, " ").trim();
  }

  function asNumber(key) {
    var cleaned = key.replace(/[$,%]/g, "").replace(/,/g, "").trim();
    if (!/^-?\d+(\.\d+)?$/.test(cleaned)) return null;
    return parseFloat(cleaned);
  }

  function compare(a, b, numeric) {
    if (numeric) return asNumber(a) - asNumber(b);
    return a.localeCompare(b, undefined, { sensitivity: "base", numeric: true });
  }

  function sortTable(table, index, th) {
    var state = table._sortState || { index: -1, dir: 0 };
    var dir = state.index === index ? (state.dir === 1 ? -1 : state.dir === -1 ? 0 : 1) : 1;
    var headers = table.querySelectorAll("thead th");
    headers.forEach(function (h) {
      h.setAttribute("aria-sort", "none");
      var ind = h.querySelector(".sort-indicator");
      if (ind) ind.textContent = "";
    });
    if (dir === 0) {
      table.querySelectorAll("tbody").forEach(function (tbody) {
        (tbody._originalRows || []).forEach(function (row) {
          tbody.appendChild(row);
        });
      });
      table._sortState = { index: -1, dir: 0 };
      return;
    }
    th.setAttribute("aria-sort", dir === 1 ? "ascending" : "descending");
    var indicator = th.querySelector(".sort-indicator");
    if (indicator) indicator.textContent = dir === 1 ? " ▲" : " ▼";
    table.querySelectorAll("tbody").forEach(function (tbody) {
      var rows = Array.prototype.slice.call(tbody.rows);
      var keyed = rows.map(function (row) {
        return { row: row, key: keyOf(row.cells[index]) };
      });
      var numeric = keyed.every(function (x) {
        return x.key === "" || asNumber(x.key) !== null;
      });
      var filled = keyed.filter(function (x) {
        return x.key !== "";
      });
      var empty = keyed.filter(function (x) {
        return x.key === "";
      });
      filled.sort(function (a, b) {
        return compare(a.key, b.key, numeric) * dir;
      });
      filled.concat(empty).forEach(function (x) {
        tbody.appendChild(x.row);
      });
    });
    table._sortState = { index: index, dir: dir };
  }

  document.querySelectorAll("table.table").forEach(function (table) {
    if (table.hasAttribute("data-no-sort")) return;
    table.querySelectorAll("tbody").forEach(function (tbody) {
      tbody._originalRows = Array.prototype.slice.call(tbody.rows);
    });
    table.querySelectorAll("thead th").forEach(function (th, index) {
      if (th.hasAttribute("data-no-sort")) return;
      th.classList.add("sortable");
      th.setAttribute("role", "button");
      th.setAttribute("tabindex", "0");
      th.setAttribute("aria-sort", "none");
      th.title = "Sort by " + th.textContent.trim();
      var indicator = document.createElement("span");
      indicator.className = "sort-indicator";
      indicator.setAttribute("aria-hidden", "true");
      th.appendChild(indicator);
      th.addEventListener("click", function () {
        sortTable(table, index, th);
      });
      th.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          sortTable(table, index, th);
        }
      });
    });
  });
})();
