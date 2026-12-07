"use strict";

const $ = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
const COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
const compass = (azimuth) => COMPASS[Math.round(azimuth / 45) % 8];
const clock = (iso) => new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
const day = (iso) => new Date(iso).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });

const map = typeof L === "undefined" ? null : L.map("map", { worldCopyJump: true }).setView([25, 0], 1);
if (map) {
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 7,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);
}
const layers = map ? L.layerGroup().addTo(map) : null;
let latest = 0;

async function get(path, params) {
  const response = await fetch(`${path}?${new URLSearchParams(params)}`);
  if (!response.ok) throw new Error(`the server answered ${response.status}`);
  return response.json();
}

function shape(tag, attributes, text) {
  const element = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  if (text) element.textContent = text;
  $("sky").append(element);
}

// Polar projection: radius is the zenith angle, north up, east to the right.
function project(point) {
  const radius = ((90 - point.elevation) / 90) * 100;
  const angle = (point.azimuth * Math.PI) / 180;
  return [radius * Math.sin(angle), -radius * Math.cos(angle)];
}

function drawSky(pass) {
  $("sky").replaceChildren();
  for (const r of [100, 66.7, 33.3]) shape("circle", { r, class: "ring" });
  shape("line", { x1: -100, x2: 100, y1: 0, y2: 0 });
  shape("line", { x1: 0, x2: 0, y1: -100, y2: 100 });
  for (const [label, x, y] of [["N", 0, -110], ["E", 110, 0], ["S", 0, 110], ["W", -110, 0]]) {
    shape("text", { x, y }, label);
  }
  if (!pass) return;
  pass.track.slice(1).forEach((point, i) => {
    const [x1, y1] = project(pass.track[i]);
    const [x2, y2] = project(point);
    const style = `stroke:${point.sunlit ? "var(--lit)" : "var(--muted)"};stroke-width:3;stroke-linecap:round`;
    shape("line", { x1, y1, x2, y2, style });
  });
  for (const [point, label] of [[pass.rise, "rise"], [pass.set, "set"]]) {
    const [x, y] = project(point);
    shape("circle", { cx: x, cy: y, r: 4, style: "fill:var(--accent)" });
    shape("text", { x: x * 0.82, y: y * 0.82 }, `${label} ${clock(point.time)}`);
  }
  $("skylabel").textContent =
    `${day(pass.rise.time)}, highest ${pass.culmination.elevation}° at ${clock(pass.culmination.time)}. Yellow: in sunlight.`;
}

function showPasses(passes) {
  const rows = passes.map((pass) => {
    const row = document.createElement("tr");
    row.tabIndex = 0;
    const minutes = Math.round((new Date(pass.set.time) - new Date(pass.rise.time)) / 60000);
    const cells = [
      `${day(pass.rise.time)} ${clock(pass.rise.time)}`,
      `${minutes} min`,
      `${Math.round(pass.culmination.elevation)}°`,
      `${compass(pass.rise.azimuth)} → ${compass(pass.set.azimuth)}`,
      pass.visible ? "★ visible" : "",
    ];
    for (const text of cells) row.insertCell().textContent = text;
    row.lastChild.className = "badge";
    const select = () => {
      for (const other of $("passes").rows) other.removeAttribute("aria-selected");
      row.setAttribute("aria-selected", "true");
      drawSky(pass);
    };
    row.addEventListener("click", select);
    row.addEventListener("keydown", (event) => event.key === "Enter" && select());
    return row;
  });
  $("passes").replaceChildren(...rows);
  drawSky(null);
  rows[0]?.click();
}

function showTrack(points, lat, lon) {
  if (!layers) return;
  layers.clearLayers();
  const segments = [[]];
  points.forEach((point, i) => {
    // Break the line where it wraps around the date line.
    if (i && Math.abs(point.lon - points[i - 1].lon) > 180) segments.push([]);
    segments.at(-1).push([point.lat, point.lon]);
  });
  L.polyline(segments, { color: "#d1495b", weight: 3 }).addTo(layers);
  if (points.length) {
    L.circleMarker([points[0].lat, points[0].lon], { radius: 7, color: "#d1495b", fillOpacity: 1 })
      .bindTooltip("now").addTo(layers);
  }
  L.circleMarker([lat, lon], { radius: 6, color: "#1d4ed8", fillOpacity: 1 }).bindTooltip("you").addTo(layers);
}

async function update() {
  const request = ++latest;
  const norad_id = $("satellite").value;
  const [lat, lon] = [$("lat").value, $("lon").value];
  $("status").textContent = "Computing…";
  try {
    const [result, track] = await Promise.all([
      get("api/passes", { norad_id, lat, lon, min_elevation: $("elevation").value, visible_only: $("visible").checked }),
      get("api/track", { norad_id }),
    ]);
    if (request !== latest) return;
    showPasses(result.passes);
    showTrack(track.points, lat, lon);
    $("status").textContent = result.passes.length ? "" : "No passes match in the next 5 days.";
    $("data").textContent =
      `Orbital elements are ${result.satellite.age_days.toFixed(1)} days old (epoch ${result.satellite.epoch}).`;
  } catch (error) {
    if (request === latest) $("status").textContent = `Could not load: ${error.message}.`;
  }
}

$("form").addEventListener("submit", (event) => {
  event.preventDefault();
  update();
});
$("locate").addEventListener("click", () => {
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => {
      $("lat").value = coords.latitude.toFixed(4);
      $("lon").value = coords.longitude.toFixed(4);
      update();
    },
    () => { $("status").textContent = "Location not available; type the coordinates."; },
  );
});

get("api/satellites", {}).then((satellites) => {
  $("satellite").replaceChildren(...satellites.map((s) => new Option(s.name, s.norad_id)));
  $("satellite").value = "25544";
  update();
}).catch((error) => { $("status").textContent = `Could not load: ${error.message}.`; });
