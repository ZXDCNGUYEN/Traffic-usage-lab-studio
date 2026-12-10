"use strict";

(() => {
  const NS = "http://www.w3.org/2000/svg";
  const PALETTE = [
    "var(--chart-blue, var(--blue))",
    "var(--chart-teal, color-mix(in srgb, var(--teal) 56%, var(--ink)))",
    "var(--chart-amber, color-mix(in srgb, var(--amber) 58%, var(--ink)))",
    "var(--chart-purple, color-mix(in srgb, var(--blue) 66%, var(--red)))",
    "var(--chart-red, color-mix(in srgb, var(--red) 74%, var(--ink)))",
    "var(--chart-gray, var(--muted))",
  ];
  const TYPES = {
    pie: ["Hình quạt tròn", "Pie chart"],
    donut: ["Biểu đồ vành khuyên", "Donut chart"],
    bar: ["Biểu đồ cột", "Bar chart"],
    line: ["Biểu đồ đường", "Line chart"],
    area: ["Biểu đồ vùng", "Area chart"],
  };
  const charts = new WeakMap();

  function svgNode(tag, attributes = {}, text) {
    const element = document.createElementNS(NS, tag);
    for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
    if (text !== undefined) element.textContent = text;
    return element;
  }

  function legend(host, entries) {
    const container = document.createElement("div");
    container.className = "insight-legend";
    container.style.printColorAdjust = "exact";
    for (const { text, color } of entries) {
      const entry = document.createElement("span");
      const swatch = document.createElement("i");
      swatch.setAttribute("aria-hidden", "true");
      swatch.style.backgroundColor = color;
      entry.append(swatch, document.createTextNode(text));
      container.append(entry);
    }
    host.append(container);
  }

  function drawComposition(svg, values, type, format, unit, center, addMark) {
    const total = values.reduce((sum, row) => sum + row.value, 0);
    const percent = new Intl.NumberFormat(format.resolvedOptions().locale, {
      style: "percent", maximumFractionDigits: 1,
    });
    const radius = type === "pie" ? 55 : 83;
    const circumference = 2 * Math.PI * radius;
    let offset = 0;
    const entries = [];
    values.forEach((row, index) => {
      const share = row.value / total;
      const color = PALETTE[index % PALETTE.length];
      const text = `${row.label} · ${format.format(row.value)} ${unit} (${percent.format(share)})`.trim();
      entries.push({ color, text });
      if (share === 0) return;
      const length = share * circumference;
      const gap = share === 1 ? 0 : Math.min(2, length / 3);
      addMark(svgNode("circle", {
        cx: center, cy: 130, r: radius, fill: "none", stroke: color,
        "stroke-width": type === "pie" ? 110 : 44,
        "stroke-dasharray": `${length - gap} ${circumference - length + gap}`,
        "stroke-dashoffset": -offset, transform: `rotate(-90 ${center} 130)`,
      }), text);
      offset += length;
    });
    if (type === "donut") {
      svg.append(svgNode("text", {
        x: center, y: 137, "text-anchor": "middle", fill: "currentColor", "font-size": 20,
        "aria-hidden": "true",
      }, format.format(total)));
    }
    return entries;
  }

  function drawSeries(svg, values, type, format, unit, width, addMark) {
    const left = 50;
    const right = width - 16;
    const plotWidth = right - left;
    const bottom = 216;
    const maximum = Math.max(1, ...values.map(row => row.value));
    const y = value => bottom - 182 * value / maximum;
    const x = index => type === "bar"
      ? left + plotWidth * (index + 0.5) / values.length
      : values.length === 1 ? left + plotWidth / 2 : left + plotWidth * index / (values.length - 1);

    for (let tick = 0; tick <= 4; tick++) {
      const value = maximum * tick / 4;
      svg.append(
        svgNode("line", {
          x1: left, y1: y(value), x2: right, y2: y(value),
          stroke: "var(--line-strong)", "aria-hidden": "true",
        }),
        svgNode("text", {
          x: left - 6, y: y(value) + 4, "text-anchor": "end", fill: "currentColor",
          "font-size": 11, "aria-hidden": "true",
        }, format.format(value)),
      );
    }

    const color = PALETTE[0];
    if (type !== "bar") {
      const points = values.map((row, index) => `${x(index)},${y(row.value)}`).join(" ");
      if (type === "area") {
        svg.append(svgNode("polygon", {
          points: `${x(0)},${bottom} ${points} ${x(values.length - 1)},${bottom}`,
          fill: color, opacity: 0.2, "aria-hidden": "true",
        }));
      }
      svg.append(svgNode("polyline", {
        points, fill: "none", stroke: color, "stroke-width": 3, "aria-hidden": "true",
      }));
    }

    const barWidth = Math.min(40, plotWidth / values.length * 0.75);
    const tickCount = width < 400 ? 3 : 5;
    const labelStep = Math.max(1, Math.ceil((values.length - 1) / (tickCount - 1)));
    values.forEach((row, index) => {
      const text = `${row.label} · ${format.format(row.value)} ${unit}`.trim();
      const mark = type === "bar"
        ? svgNode("rect", {
          x: x(index) - barWidth / 2, y: Math.min(bottom - 2, y(row.value)),
          width: barWidth, height: Math.max(2, bottom - y(row.value)), fill: color, rx: 2,
        })
        : svgNode("circle", { cx: x(index), cy: y(row.value), r: 4, fill: color });
      addMark(mark, text);

      const first = index === 0;
      const last = index === values.length - 1;
      if (first || last || (index % labelStep === 0 && values.length - 1 - index >= labelStep)) {
        let anchor = "middle";
        if (type !== "bar" && values.length > 1) anchor = first ? "start" : last ? "end" : "middle";
        svg.append(svgNode("text", {
          x: x(index), y: 240, "text-anchor": anchor, fill: "currentColor", "font-size": 11,
          "aria-hidden": "true",
        }, row.label.slice(0, width < 400 ? 12 : 18)));
      }
    });
    return unit ? [{ text: unit, color }] : [];
  }

  function draw(host, data, type = "line", unit = "") {
    charts.set(host, { data, type, unit });
    host.dataset.trafficChart = "";
    host.replaceChildren();
    const values = data
      .filter(row => Number.isFinite(row.value) && row.value >= 0)
      .map(row => ({ label: String(row.label ?? ""), value: row.value }));
    const composition = type === "pie" || type === "donut";
    const english = document.documentElement.lang === "en";
    if (!values.length || (composition && !values.some(row => row.value > 0))) {
      const empty = document.createElement("p");
      empty.className = "insight-empty";
      empty.dataset.i18n = "chart.empty";
      empty.setAttribute("role", "status");
      empty.textContent = english ? "There is not enough data to draw this chart." : "Chưa đủ dữ liệu để vẽ biểu đồ.";
      host.append(empty);
      return;
    }

    const format = new Intl.NumberFormat(english ? "en" : "vi-VN", { maximumFractionDigits: 2 });
    const width = Math.max(280, Math.min(600, host.clientWidth || 600));
    const title = (TYPES[type] || TYPES.line)[Number(english)];
    const svg = svgNode("svg", {
      viewBox: `0 0 ${width} 260`, class: "insight-chart", role: "group",
      "aria-label": unit ? `${title} · ${unit}` : title,
    });
    svg.style.background = "var(--paper)";
    svg.style.printColorAdjust = "exact";
    const plot = document.createElement("div");
    plot.style.position = "relative";
    const tooltip = document.createElement("div");
    tooltip.setAttribute("role", "tooltip");
    tooltip.hidden = true;
    Object.assign(tooltip.style, {
      position: "absolute", top: "0", right: "0", maxWidth: "100%", pointerEvents: "none",
      background: "var(--paper)", color: "var(--ink)", border: "1px solid var(--line-strong)",
      borderRadius: "var(--radius-sm)", padding: "4px 8px", fontSize: "0.875rem",
    });
    plot.append(svg, tooltip);
    host.append(plot);

    const marks = [];
    function addMark(mark, text) {
      const index = marks.length;
      marks.push(mark);
      mark.setAttribute("role", "img");
      mark.setAttribute("aria-label", text);
      mark.setAttribute("tabindex", index === 0 ? "0" : "-1");
      const show = () => {
        tooltip.textContent = text;
        tooltip.hidden = false;
      };
      const hide = () => { tooltip.hidden = true; };
      mark.addEventListener("pointerenter", show);
      mark.addEventListener("pointerleave", () => {
        if (document.activeElement !== mark) hide();
      });
      mark.addEventListener("focus", () => {
        mark.style.filter = "drop-shadow(0 0 2px var(--ink))";
        show();
      });
      mark.addEventListener("blur", () => {
        mark.style.removeProperty("filter");
        hide();
      });
      mark.addEventListener("keydown", event => {
        let next;
        switch (event.key) {
          case "ArrowLeft": next = (index + marks.length - 1) % marks.length; break;
          case "ArrowRight": next = (index + 1) % marks.length; break;
          case "Home": next = 0; break;
          case "End": next = marks.length - 1; break;
          case "Escape": hide(); return;
          default: return;
        }
        event.preventDefault();
        mark.setAttribute("tabindex", "-1");
        marks[next].setAttribute("tabindex", "0");
        marks[next].focus();
      });
      svg.append(mark);
    }

    const entries = composition
      ? drawComposition(svg, values, type, format, unit, width / 2, addMark)
      : drawSeries(svg, values, type, format, unit, width, addMark);
    if (entries.length) legend(host, entries);
  }

  document.addEventListener("change", event => {
    if (event.target.id !== "language-select") return;
    for (const host of document.querySelectorAll("[data-traffic-chart]")) {
      const chart = charts.get(host);
      draw(host, chart.data, chart.type, chart.unit);
    }
  });

  window.TrafficCharts = { draw };
})();
