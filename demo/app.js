"use strict";

const $ = (id) => document.getElementById(id);
const MISSION_DURATION = 90;

let data = null;
let missionTime = 0;
let playing = true;
let speed = 1;
let lastFrame = performance.now();
let canvasSize = { w: 0, h: 0, dpr: 1 };

async function loadData() {
  const response = await fetch("./data/scenario_summary.json");
  if (!response.ok) throw new Error(`Could not load scenario data: ${response.status}`);
  return response.json();
}

function clamp(value, low, high) {
  return Math.max(low, Math.min(high, value));
}

function lerp(a, b, amount) {
  return a + (b - a) * amount;
}

function easeInOut(value) {
  const t = clamp(value, 0, 1);
  return t * t * (3 - 2 * t);
}

function fitCanvas() {
  const canvas = $("missionCanvas");
  const rect = canvas.getBoundingClientRect();
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.max(1, Math.round(rect.width * dpr));
  canvas.height = Math.max(1, Math.round(rect.height * dpr));
  canvasSize = { w: rect.width, h: rect.height, dpr };
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return ctx;
}

function starField(ctx, w, h) {
  ctx.fillStyle = "#020611";
  ctx.fillRect(0, 0, w, h);

  const gradient = ctx.createRadialGradient(w * 0.72, h * 0.33, 10, w * 0.72, h * 0.33, w * 0.62);
  gradient.addColorStop(0, "rgba(40,79,126,.19)");
  gradient.addColorStop(0.55, "rgba(11,31,58,.10)");
  gradient.addColorStop(1, "rgba(2,6,17,0)");
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, w, h);

  ctx.fillStyle = "rgba(190,215,255,.72)";
  for (let i = 0; i < 145; i++) {
    const x = ((i * 83.731) % 997) / 997 * w;
    const y = ((i * 47.177 + 19) % 701) / 701 * h;
    const r = i % 19 === 0 ? 1.25 : i % 7 === 0 ? 0.75 : 0.42;
    ctx.globalAlpha = 0.35 + (i % 5) * 0.12;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.globalAlpha = 1;
}

function drawEarth(ctx, w, h, time) {
  const radius = w * 0.19;
  const cx = w * 0.5;
  const cy = h + radius * 0.72;

  const glow = ctx.createRadialGradient(cx, cy - radius * 0.1, radius * 0.82, cx, cy, radius * 1.12);
  glow.addColorStop(0, "rgba(79,173,215,.12)");
  glow.addColorStop(0.55, "rgba(54,159,206,.42)");
  glow.addColorStop(0.72, "rgba(17,91,153,.62)");
  glow.addColorStop(1, "rgba(5,18,48,.0)");
  ctx.fillStyle = glow;
  ctx.beginPath();
  ctx.arc(cx, cy, radius * 1.12, Math.PI, 0);
  ctx.fill();

  ctx.save();
  ctx.beginPath();
  ctx.arc(cx, cy, radius, Math.PI, 0);
  ctx.clip();
  ctx.fillStyle = "#09172a";
  ctx.fillRect(cx - radius, cy - radius, radius * 2, radius);

  ctx.strokeStyle = "rgba(90,174,215,.72)";
  ctx.lineWidth = 1.5;
  for (let i = 0; i < 7; i++) {
    const y = cy - radius * (0.24 + i * 0.12);
    ctx.beginPath();
    ctx.moveTo(cx - radius, y);
    ctx.bezierCurveTo(cx - radius * .45, y - 12, cx + radius * .28, y + 14, cx + radius, y - 5);
    ctx.stroke();
  }

  ctx.fillStyle = "rgba(79,132,137,.42)";
  ctx.beginPath();
  ctx.moveTo(cx - radius * .62, cy - radius * .7);
  ctx.bezierCurveTo(cx - radius * .42, cy - radius * .94, cx - radius * .28, cy - radius * .78, cx - radius * .34, cy - radius * .54);
  ctx.bezierCurveTo(cx - radius * .55, cy - radius * .5, cx - radius * .7, cy - radius * .57, cx - radius * .62, cy - radius * .7);
  ctx.fill();
  ctx.restore();

  ctx.strokeStyle = "rgba(102,240,209,.26)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.arc(cx, cy, radius, Math.PI, 0);
  ctx.stroke();

  if (time > 64) {
    ctx.strokeStyle = "rgba(255,181,105,.18)";
    ctx.beginPath();
    ctx.arc(cx, cy, radius * 1.07, Math.PI * 1.08, Math.PI * 1.92);
    ctx.stroke();
  }
}

function drawRocket(ctx, x, y, angle, scale, stage, boosterVisible) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  ctx.scale(scale, scale);

  if (boosterVisible) {
    ctx.fillStyle = "#cbd7e4";
    ctx.fillRect(-8, 7, 16, 58);
    ctx.fillStyle = "#7e91a6";
    ctx.fillRect(-8, 51, 16, 6);
    ctx.fillStyle = "#edf5ff";
    ctx.beginPath();
    ctx.moveTo(-8, 7); ctx.lineTo(0, -5); ctx.lineTo(8, 7); ctx.closePath(); ctx.fill();
  }

  if (stage === "upper" || !boosterVisible) {
    ctx.fillStyle = "#dfe8f1";
    ctx.fillRect(-6, -29, 12, 38);
    ctx.fillStyle = "#93a8bb";
    ctx.fillRect(-6, 4, 12, 5);
    ctx.fillStyle = "#edf5ff";
    ctx.beginPath();
    ctx.moveTo(-6,-29); ctx.lineTo(0,-39); ctx.lineTo(6,-29); ctx.closePath(); ctx.fill();
  }

  ctx.fillStyle = "#5d6f82";
  ctx.fillRect(-4, 64, 8, 5);
  ctx.restore();
}

function drawFlame(ctx, x, y, angle, size) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  ctx.beginPath();
  ctx.moveTo(-7, 65);
  ctx.quadraticCurveTo(-14, 65 + size * .7, 0, 65 + size);
  ctx.quadraticCurveTo(14, 65 + size * .7, 7, 65);
  ctx.closePath();
  const flame = ctx.createLinearGradient(0, 64, 0, 65 + size);
  flame.addColorStop(0, "rgba(255,255,255,.95)");
  flame.addColorStop(.24, "rgba(102,240,209,.9)");
  flame.addColorStop(.7, "rgba(78,153,255,.75)");
  flame.addColorStop(1, "rgba(78,153,255,0)");
  ctx.fillStyle = flame;
  ctx.fill();
  ctx.restore();
}

function drawSatellites(ctx, cx, cy, angle, count) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(angle);
  for (let i = 0; i < count; i++) {
    const orbit = i - (count - 1) / 2;
    const sx = orbit * 18;
    const sy = -10 - Math.abs(orbit) * 4;
    ctx.fillStyle = "#8fa1b4";
    ctx.fillRect(sx - 3, sy - 3, 6, 6);
    ctx.fillStyle = "#4e7e9a";
    ctx.fillRect(sx - 12, sy - 2, 8, 4);
    ctx.fillRect(sx + 4, sy - 2, 8, 4);
  }
  ctx.restore();
}

function phaseForTime(time) {
  if (time < 9) return { name: "PAD HOLD", callout: "All systems nominal", progress: time / MISSION_DURATION };
  if (time < 21) return { name: "LIFTOFF / ASCENT", callout: "Engines at full thrust", progress: time / MISSION_DURATION };
  if (time < 29) return { name: "MAX-Q", callout: "Aerodynamic corridor", progress: time / MISSION_DURATION };
  if (time < 39) return { name: "MECO / SEPARATION", callout: "Booster separation commanded", progress: time / MISSION_DURATION };
  if (time < 50) return { name: "UPPER STAGE", callout: "Orbit insertion burn", progress: time / MISSION_DURATION };
  if (time < 64) return { name: "SATELLITE DEPLOY", callout: "Payload deployment sequence", progress: time / MISSION_DURATION };
  if (time < 78) return { name: "ATMOSPHERIC ENTRY", callout: "Booster reentry burn", progress: time / MISSION_DURATION };
  return { name: "POWERED LANDING", callout: "Tower catch corridor", progress: time / MISSION_DURATION };
}

function drawMission(ctx) {
  const { w, h } = canvasSize;
  starField(ctx, w, h);
  drawEarth(ctx, w, h, missionTime);

  const t = missionTime;
  let rocketX = w * .22;
  let rocketY = h * .78;
  let angle = -.02;
  let scale = clamp(Math.min(w / 860, h / 500), .72, 1.12);
  let boosterVisible = true;
  let upperVisible = false;
  let satellites = 0;
  let flameSize = 28;

  if (t < 9) {
    rocketX = w * .22;
    rocketY = h * .78;
  } else if (t < 39) {
    const p = easeInOut((t - 9) / 30);
    rocketX = lerp(w * .22, w * .67, p);
    rocketY = lerp(h * .78, h * .18, p);
    angle = lerp(-.02, .48, p);
  } else if (t < 50) {
    boosterVisible = false;
    upperVisible = true;
    const p = easeInOut((t - 39) / 11);
    rocketX = lerp(w * .67, w * .74, p);
    rocketY = lerp(h * .18, h * .24, p);
    angle = lerp(.48, .12, p);
  } else if (t < 64) {
    boosterVisible = false;
    upperVisible = true;
    satellites = t < 58 ? 1 : t < 60 ? 2 : 3;
    const p = easeInOut((t - 50) / 14);
    rocketX = lerp(w * .74, w * .82, p);
    rocketY = lerp(h * .24, h * .32, p);
    angle = lerp(.12, -.18, p);
  } else if (t < 78) {
    boosterVisible = true;
    upperVisible = false;
    const p = easeInOut((t - 64) / 14);
    rocketX = lerp(w * .82, w * .57, p);
    rocketY = lerp(h * .32, h * .56, p);
    angle = lerp(-2.65, -2.12, p);
    flameSize = 44;
  } else {
    boosterVisible = true;
    upperVisible = false;
    const p = easeInOut((t - 78) / 12);
    rocketX = lerp(w * .57, w * .40, p);
    rocketY = lerp(h * .56, h * .72, p);
    angle = lerp(-2.12, -1.70, p);
    flameSize = 20 + (1 - p) * 18;
  }

  ctx.save();
  ctx.setLineDash([4, 8]);
  ctx.strokeStyle = "rgba(102,240,209,.12)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  if (missionTime < 64) {
    ctx.moveTo(w * .22, h * .78);
    ctx.bezierCurveTo(w * .32, h * .69, w * .55, h * .32, w * .82, h * .32);
  } else {
    ctx.moveTo(w * .82, h * .32);
    ctx.bezierCurveTo(w * .68, h * .48, w * .48, h * .62, w * .40, h * .72);
  }
  ctx.stroke();
  ctx.restore();

  if (missionTime >= 9 && missionTime < 64 && boosterVisible) {
    drawFlame(ctx, rocketX, rocketY, angle, flameSize);
  } else if ((missionTime >= 64 && missionTime < 78) || missionTime >= 78) {
    drawFlame(ctx, rocketX, rocketY, angle, flameSize);
  }

  drawRocket(ctx, rocketX, rocketY, angle, scale, upperVisible ? "upper" : "booster", boosterVisible);
  if (satellites > 0) {
    drawSatellites(ctx, rocketX + 26, rocketY - 10, angle, satellites);
  }

  if (missionTime >= 64) {
    ctx.strokeStyle = "rgba(255,181,105,.26)";
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(w * .40 - 44, h * .72 - 3);
    ctx.lineTo(w * .40 - 14, h * .72 - 3);
    ctx.stroke();
  }

  ctx.fillStyle = "rgba(126,151,180,.42)";
  ctx.font = "9px ui-monospace, SFMono-Regular, monospace";
  ctx.fillText("LAT 28.6082° N", 18, h - 18);
  ctx.fillText("LON 80.6043° W", 18, h - 7);
}

function interpolateAltitude(time) {
  if (time < 9) return lerp(0, 0.1, time / 9);
  if (time < 39) return lerp(0.1, 180, easeInOut((time - 9) / 30));
  if (time < 50) return lerp(180, 280, easeInOut((time - 39) / 11));
  if (time < 64) return lerp(280, 540, easeInOut((time - 50) / 14));
  if (time < 78) return lerp(540, 65, easeInOut((time - 64) / 14));
  return lerp(65, 0.04, easeInOut((time - 78) / 12));
}

function interpolateVelocity(time) {
  if (time < 9) return lerp(0, 120, time / 9);
  if (time < 39) return lerp(120, 4700, easeInOut((time - 9) / 30));
  if (time < 64) return lerp(4700, 7800, easeInOut((time - 39) / 25));
  if (time < 78) return lerp(7800, 2500, easeInOut((time - 64) / 14));
  return lerp(2500, 12, easeInOut((time - 78) / 12));
}

function formatClock(time) {
  const total = Math.floor(time);
  return `T+ ${String(Math.floor(total / 60)).padStart(2,"0")}:${String(total % 60).padStart(2,"0")}`;
}

function updateTelemetry() {
  const phase = phaseForTime(missionTime);
  const altitude = interpolateAltitude(missionTime);
  const velocity = interpolateVelocity(missionTime);
  const maxQ = data ? data.descent.peak_dynamic_pressure_pa : 340647;
  const peakHeat = data ? data.descent.peak_heating_mw_m2 : 12;

  const q = missionTime < 9 ? 0 :
    missionTime < 39 ? maxQ * Math.sin(clamp((missionTime - 9) / 30, 0, 1) * Math.PI) :
      missionTime >= 64 && missionTime < 78 ? maxQ * 0.42 * Math.sin(clamp((missionTime - 64) / 14, 0, 1) * Math.PI) : maxQ * .05;
  const heat = missionTime >= 64 && missionTime < 78
    ? peakHeat * Math.sin(clamp((missionTime - 64) / 14, 0, 1) * Math.PI)
    : missionTime >= 78 ? peakHeat * .15 : 0.02;

  $("missionClock").textContent = formatClock(missionTime);
  $("flightPhase").textContent = phase.name;
  $("stageCallout").querySelector("strong").textContent = phase.callout;
  $("altitudeMetric").textContent = `${altitude.toFixed(1)} km`;
  $("velocityMetric").textContent = `${Math.round(velocity).toLocaleString()} m/s`;
  $("machMetric").textContent = `M ${(velocity / 343).toFixed(2)}`;
  $("qMetric").textContent = q < 1000 ? `${q.toFixed(0)} Pa` : `${(q / 1000).toFixed(1)} kPa`;
  $("heatMetric").textContent = `${heat.toFixed(2)} MW/m²`;
  $("qPhase").textContent = q > maxQ * .75 ? "MAX-Q APPROACH" : "CORRIDOR";
  $("heatPhase").textContent = heat > peakHeat * .5 ? "SOAK ACTIVE" : heat > .2 ? "WARMING" : "COLD";

  $("timelineProgress").style.width = `${phase.progress * 90}%`;
  document.querySelectorAll(".phase").forEach((button) => {
    const start = Number(button.dataset.start);
    const next = button.nextElementSibling ? Number(button.nextElementSibling.dataset.start) : MISSION_DURATION;
    button.classList.toggle("active", missionTime >= start && missionTime < next);
  });

  const upper = missionTime >= 39 && missionTime < 64;
  const entry = missionTime >= 64;
  const land = missionTime >= 78;
  $("propulsionBar").style.width = missionTime < 78 && missionTime >= 9 ? "92%" : land ? "32%" : "100%";
  $("propulsionValue").textContent = missionTime < 9 ? "READY" : upper ? "UPPER" : entry ? "RETURN" : "NOMINAL";
  $("guidanceBar").style.width = `${80 + Math.sin(missionTime * .18) * 8}%`;
  $("guidanceValue").textContent = land ? "CATCH" : "NOMINAL";
  $("tvcBar").style.width = missionTime >= 64 ? "78%" : "94%";
  $("tvcValue").textContent = missionTime >= 64 ? "ENTRY" : "ENABLED";
  $("tpsValue").textContent = `${clamp(Math.round(heat / Math.max(peakHeat, 1) * 100), 0, 100)}%`;
  $("tpsBar").style.width = `${clamp(Math.round(heat / Math.max(peakHeat, 1) * 100), 4, 100)}%`;
}

function updateStaticMetrics() {
  if (!data) return;
  $("turnMetric").textContent = `${data.turnaround.mean_turnaround_hr.toFixed(1)} hr`;
  const cadence = data.controls.cadence;
  const cost = data.economics.find((item) => item.cadence === cadence && item.failure === 0.08)
    || data.economics.find((item) => item.cadence === cadence)
    || data.economics[0];
  $("costMetric").textContent = cost ? `$${cost.cost_usd_per_kg.toFixed(0)} / kg` : "--";
  $("catchMetric").textContent = `${(Math.max(...data.dispersion.ellipse_axes_m) / 1000).toFixed(2)} km 95%`;
  $("qMetric").textContent = `${(data.descent.peak_dynamic_pressure_pa / 1000).toFixed(1)} kPa`;
  $("heatMetric").textContent = `${data.descent.peak_heating_mw_m2.toFixed(2)} MW/m²`;
}

function bindControls() {
  $("playPause").addEventListener("click", () => {
    playing = !playing;
    $("playPause").textContent = playing ? "Ⅱ" : "▶";
    $("playState").textContent = playing ? "PLAYING" : "PAUSED";
  });
  $("restart").addEventListener("click", () => {
    missionTime = 0;
    playing = true;
    $("playPause").textContent = "Ⅱ";
    $("playState").textContent = "PLAYING";
  });
  $("speed").addEventListener("change", (event) => { speed = Number(event.target.value); });

  for (const [id, output, suffix] of [
    ["wind", "windOut", " m/s/km"],
    ["cadence", "cadenceOut", " flights"],
    ["reserve", "reserveOut", "%"],
  ]) {
    $(id).addEventListener("input", () => {
      let value = $(id).value;
      if (id === "reserve") value = `${value}%`;
      else value = `${value}${suffix}`;
      $(output).textContent = value;
      if (data) {
        data.controls[id === "wind" ? "wind_shear" : id === "cadence" ? "cadence" : "reserve_fuel"] =
          id === "reserve" ? Number($(id).value) / 100 : Number($(id).value);
      }
      updateStaticMetrics();
    });
  }

  document.querySelectorAll(".phase").forEach((button) => {
    button.addEventListener("click", () => {
      missionTime = Number(button.dataset.start);
      updateTelemetry();
    });
  });

  window.addEventListener("resize", () => fitCanvas());
}

function animate(now) {
  const elapsed = Math.min((now - lastFrame) / 1000, 0.1);
  lastFrame = now;
  if (playing) {
    missionTime += elapsed * speed;
    if (missionTime >= MISSION_DURATION) missionTime = 0;
  }
  const ctx = fitCanvas();
  drawMission(ctx);
  updateTelemetry();
  requestAnimationFrame(animate);
}

loadData().then((loaded) => {
  data = loaded;
  $("wind").value = String(Math.round(loaded.controls.wind_shear));
  $("cadence").value = String(loaded.controls.cadence);
  $("reserve").value = String(Math.round(loaded.controls.reserve_fuel * 100));
  $("windOut").textContent = `${loaded.controls.wind_shear.toFixed(1)} m/s/km`;
  $("cadenceOut").textContent = `${loaded.controls.cadence} flights`;
  $("reserveOut").textContent = `${Math.round(loaded.controls.reserve_fuel * 100)}%`;
  bindControls();
  updateStaticMetrics();
  requestAnimationFrame(animate);
}).catch((error) => {
  const canvas = $("missionCanvas");
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#ffb86b";
  ctx.font = "14px system-ui";
  ctx.fillText(`Unable to load mission telemetry: ${error.message}`, 20, 30);
});
