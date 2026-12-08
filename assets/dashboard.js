const formatNumber = (value, digits = 2) =>
  new Intl.NumberFormat("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits }).format(value);
const formatCount = (value) => new Intl.NumberFormat("en-US").format(value);
const formatPct = (value, digits = 2) => `${formatNumber(value * 100, digits)}%`;
const money = (value) => `$${formatNumber(value)}`;
const formatP = (value) => value.toExponential(2).replace("e-", "e−");
const svgNode = (tag, attributes = {}, text = "") => {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  Object.entries(attributes).forEach(([key, value]) => node.setAttribute(key, value));
  if (text) node.textContent = text;
  return node;
};

function showDataError(error) {
  const alert = document.createElement("div");
  alert.className = "dashboard-error";
  alert.setAttribute("role", "alert");
  alert.textContent = `Dashboard data could not be loaded: ${error.message}. Build it with python analysis/build_dashboard_data.py and serve the site over HTTP.`;
  document.querySelector("main").prepend(alert);
}

function renderCityChart(cities, selectedCity) {
  const city = cities.find((item) => item.city === selectedCity) || cities[0];
  if (!city) return;
  const target = document.querySelector("#city-chart");
  const width = 440;
  const height = 210;
  const left = 44;
  const right = 18;
  const top = 21;
  const bottom = 36;
  const chartWidth = width - left - right;
  const chartHeight = height - top - bottom;
  const max = Math.max(city.airport.mean_fare_per_km, city.non_airport.mean_fare_per_km) * 1.28;
  const svg = svgNode("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": `${city.city}: airport pickup ${money(city.airport.mean_fare_per_km)} per kilometer; other pickup ${money(city.non_airport.mean_fare_per_km)} per kilometer` });

  for (let tick = 0; tick <= 3; tick += 1) {
    const value = (max / 3) * tick;
    const y = top + chartHeight - (value / max) * chartHeight;
    svg.append(svgNode("line", { x1: left, y1: y, x2: width - right, y2: y, class: "grid-line" }));
    svg.append(svgNode("text", { x: left - 8, y: y + 3, "text-anchor": "end", class: "axis-label" }, `$${value.toFixed(1)}`));
  }

  const values = [
    { label: "Airport pickup", value: city.airport.mean_fare_per_km, count: city.airport.n, className: "airport-fill", x: left + chartWidth * 0.30 },
    { label: "Other pickup", value: city.non_airport.mean_fare_per_km, count: city.non_airport.n, className: "other-fill", x: left + chartWidth * 0.63 },
  ];
  values.forEach((item) => {
    const barWidth = 62;
    const barHeight = (item.value / max) * chartHeight;
    const y = top + chartHeight - barHeight;
    const rect = svgNode("rect", { x: item.x - barWidth / 2, y, width: barWidth, height: barHeight, rx: 4, class: `chart-bar ${item.className}` });
    rect.append(svgNode("title", {}, `${item.label}: $${item.value.toFixed(2)}/km; n = ${formatCount(item.count)}`));
    svg.append(rect);
    svg.append(svgNode("text", { x: item.x, y: y - 7, "text-anchor": "middle", class: "chart-value" }, `$${item.value.toFixed(2)}`));
    svg.append(svgNode("text", { x: item.x, y: height - 14, "text-anchor": "middle", class: "city-label" }, item.label === "Airport pickup" ? "Airport" : "Other"));
  });
  target.replaceChildren(svg);
}

function renderHourlyChart(hourly) {
  const target = document.querySelector("#hourly-chart");
  const width = 500;
  const height = 210;
  const left = 39;
  const right = 12;
  const top = 15;
  const bottom = 30;
  const chartWidth = width - left - right;
  const chartHeight = height - top - bottom;
  const max = Math.ceil(Math.max(...hourly.flatMap((item) => [
    item.airport.mean_fare || 0,
    item.non_airport.mean_fare || 0,
  ])) / 10) * 10;
  const svg = svgNode("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": "Mean completed trip fare from midnight through 11 PM, split by airport and other pickups" });
  const x = (hour) => left + (hour / 23) * chartWidth;
  const y = (value) => top + chartHeight - (value / max) * chartHeight;

  for (let value = 0; value <= max; value += 20) {
    const py = y(value);
    svg.append(svgNode("line", { x1: left, y1: py, x2: width - right, y2: py, class: "grid-line" }));
    svg.append(svgNode("text", { x: left - 8, y: py + 3, "text-anchor": "end", class: "axis-label" }, `$${value}`));
  }

  [0, 6, 12, 18, 23].forEach((hour) => {
    svg.append(svgNode("text", { x: x(hour), y: height - 9, "text-anchor": "middle", class: "axis-label" }, `${String(hour).padStart(2, "0")}:00`));
  });

  [["airport", "line-airport", "point-airport"], ["non_airport", "line-other", "point-other"]].forEach(([key, lineClass, pointClass]) => {
    const points = hourly.filter((item) => item[key].mean_fare !== null);
    const path = points.map((item, index) => `${index ? "L" : "M"}${x(item.hour)},${y(item[key].mean_fare)}`).join(" ");
    svg.append(svgNode("path", { d: path, class: lineClass }));
    points.forEach((item) => {
      const circle = svgNode("circle", { cx: x(item.hour), cy: y(item[key].mean_fare), r: 3.2, class: pointClass });
      circle.append(svgNode("title", {}, `${String(item.hour).padStart(2, "0")}:00 · $${item[key].mean_fare.toFixed(2)} average fare · n = ${formatCount(item[key].n)}`));
      svg.append(circle);
    });
  });
  target.replaceChildren(svg);
}

function populateDashboard(data) {
  const { baseline, fare, unit_revenue: unit, cancellation, models, model_inference: inference } = data;
  document.querySelector("#hero-premium").textContent = `+${money(fare.difference)}`;
  document.querySelector("#baseline-count").textContent = formatCount(baseline.completed_trips);
  document.querySelector("#baseline-mean").textContent = money(baseline.mean_fare);
  document.querySelector("#baseline-sd").textContent = money(baseline.sd_fare);
  document.querySelector("#airport-fare").textContent = money(fare.airport.mean_fare);
  document.querySelector("#nonairport-fare").textContent = money(fare.non_airport.mean_fare);
  document.querySelector("#airport-fare-n").textContent = `n = ${formatCount(fare.airport.n)} · SD ${money(fare.airport.sd_fare)}`;
  document.querySelector("#nonairport-fare-n").textContent = `n = ${formatCount(fare.non_airport.n)} · SD ${money(fare.non_airport.sd_fare)}`;
  document.querySelector("#fare-difference").textContent = `+${money(fare.difference)}`;
  document.querySelector(".fare-card .metric-foot span").textContent =
    `Welch t = ${fare.t_statistic.toFixed(2)} · p = ${formatP(fare.p_value)}`;
  document.querySelector("#airport-unit").innerHTML = `${money(unit.airport.mean)}<small>/km</small>`;
  document.querySelector("#nonairport-unit").innerHTML = `${money(unit.non_airport.mean)}<small>/km</small>`;
  document.querySelector("#airport-unit-n").textContent = `n = ${formatCount(unit.airport.n)} · SD ${money(unit.airport.sd)}`;
  document.querySelector("#nonairport-unit-n").textContent = `n = ${formatCount(unit.non_airport.n)} · SD ${money(unit.non_airport.sd)}`;
  document.querySelector("#unit-difference").textContent = `${unit.difference < 0 ? "−" : "+"}${money(Math.abs(unit.difference))}/km`;
  document.querySelector(".unit-card .metric-foot span").textContent =
    `Welch t = ${unit.t_statistic.toFixed(2)} · p = ${formatP(unit.p_value)}`;
  document.querySelector("#airport-distance").textContent = `${formatNumber(fare.airport.mean_distance_km)} km`;
  document.querySelector("#nonairport-distance").textContent = `${formatNumber(fare.non_airport.mean_distance_km)} km`;
  document.querySelector("#airport-duration").textContent = `${formatNumber(fare.airport.mean_duration_min)} min`;
  document.querySelector("#nonairport-duration").textContent = `${formatNumber(fare.non_airport.mean_duration_min)} min`;
  document.querySelector("#airport-surge").textContent = `${formatNumber(fare.airport.mean_surge, 3)}x`;
  document.querySelector("#nonairport-surge").textContent = `${formatNumber(fare.non_airport.mean_surge, 3)}x`;

  const airportRate = cancellation.airport.rate;
  const otherRate = cancellation.non_airport.rate;
  document.querySelector("#airport-rate").textContent = formatPct(airportRate);
  document.querySelector("#nonairport-rate").textContent = formatPct(otherRate);
  document.querySelector("#airport-rate-bar").style.width = `${Math.min(100, airportRate / 0.157 * 100)}%`;
  document.querySelector("#nonairport-rate-bar").style.width = `${Math.min(100, otherRate / 0.157 * 100)}%`;
  document.querySelector("#cancel-chi2").textContent = formatNumber(cancellation.chi_squared);
  document.querySelector("#cancel-p").textContent = formatNumber(cancellation.p_value, 3);
  document.querySelector("#cancellation-counts").textContent =
    `${formatCount(cancellation.airport.cancelled_n)} / ${formatCount(cancellation.airport.n)} airport trips cancelled; ${formatCount(cancellation.non_airport.cancelled_n)} / ${formatCount(cancellation.non_airport.n)} other trips cancelled.`;
  document.querySelector("#resolved-airport-rate").textContent = formatPct(cancellation.resolved.airport.rate);
  document.querySelector("#resolved-other-rate").textContent = formatPct(cancellation.resolved.non_airport.rate);
  document.querySelector("#resolved-chi2").textContent = formatNumber(cancellation.resolved.chi_squared);
  document.querySelector("#resolved-p").textContent = formatNumber(cancellation.resolved.p_value, 3);
  document.querySelector("#airport-rider-share").textContent = formatPct(cancellation.initiators.airport.rider_share, 1);
  document.querySelector("#nonairport-rider-share").textContent = formatPct(cancellation.initiators.non_airport.rider_share, 1);

  const citySelect = document.querySelector("#city-select");
  data.cities.forEach((city) => {
    citySelect.add(new Option(city.city, city.city));
  });
  citySelect.addEventListener("change", () => renderCityChart(data.cities, citySelect.value));
  renderCityChart(data.cities, citySelect.value);
  renderHourlyChart(data.hourly);

  const numeric = models["4A numeric hour"];
  const categorical = models["4B categorical hour"];
  document.querySelector("#numeric-r2").textContent = numeric.test_r_squared.toFixed(3);
  document.querySelector("#categorical-r2").textContent = categorical.test_r_squared.toFixed(3);
  document.querySelector("#numeric-r2-bar").style.width = `${numeric.test_r_squared * 200}%`;
  document.querySelector("#categorical-r2-bar").style.width = `${categorical.test_r_squared * 200}%`;
  document.querySelector("#numeric-rmse").textContent = money(numeric.test_rmse);
  document.querySelector("#categorical-rmse").textContent = money(categorical.test_rmse);
  document.querySelector("#fare-train-r2").textContent =
    `${inference.fare_numeric_hour_r_squared.toFixed(3)} → ${inference.fare_categorical_hour_r_squared.toFixed(3)}`;
  const numericCancel = models["5A cancellation numeric hour"].roc_auc;
  const categoricalCancel = models["5B cancellation categorical hour"].roc_auc;
  document.querySelector("#cancel-auc").textContent = numericCancel.toFixed(3);
  document.querySelector("#numeric-auc").textContent = numericCancel.toFixed(3);
  document.querySelector("#categorical-auc").textContent = categoricalCancel.toFixed(3);

  const coefficientRows = inference.fare_coefficients.map((item) => {
    const row = document.createElement("tr");
    const values = [
      item.feature,
      `${item.estimate >= 0 ? "+" : "−"}$${Math.abs(item.estimate).toFixed(2)}`,
      item.t_statistic === null ? "—" : item.t_statistic.toFixed(2),
      "p < 0.0001",
    ];
    values.forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    });
    return row;
  });
  document.querySelector("#coefficient-rows").replaceChildren(...coefficientRows);

  document.querySelector("#city-gap-note").textContent =
    `Airport unit revenue is lower in all ${data.cities.length} cities. Select a city to inspect its averages.`;
}

fetch("data/dashboard.json")
  .then((response) => {
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  })
  .then(populateDashboard)
  .catch(showDataError);
