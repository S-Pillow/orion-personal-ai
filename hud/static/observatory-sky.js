"use strict";

// Orion's background: a night sky seen through an open observatory dome. It is
// drawn once per window size and then only shifts, so it costs nothing at rest.
// Every shape is drawn here. No photo or artwork is loaded.

// Orion's main stars: right ascension (hours), declination (degrees), size, color.
const ORION_STARS = Object.freeze([
  [5.919, 7.41, 2.2, "#ffc9a0"], // Betelgeuse
  [5.242, -8.20, 2.3, "#cfe2ff"], // Rigel
  [5.419, 6.35, 1.7, "#d6e6ff"], // Bellatrix
  [5.533, -.30, 1.6, "#dbe9ff"], // Mintaka
  [5.604, -1.20, 1.7, "#dbe9ff"], // Alnilam
  [5.679, -1.94, 1.6, "#dbe9ff"], // Alnitak
  [5.796, -9.67, 1.6, "#d6e6ff"], // Saiph
  [5.585, 9.93, 1.1, "#dbe9ff"], // Meissa
  [5.590, -5.91, 1.1, "#ffd9e2"], // Hatysa
]);

// The faint stars are made up, but the same every time.
function seededRandom(seed) {
  let value = seed;
  return () => {
    value = (value * 16807) % 2147483647;
    return value / 2147483647;
  };
}

function drawDust(random) {
  const sheet = document.createElement("canvas");
  sheet.width = 960;
  sheet.height = 600;
  const pen = sheet.getContext("2d");
  pen.scale(4, 4);
  pen.globalCompositeOperation = "lighter";
  for (let index = 0; index < 300; index += 1) {
    const along = random();
    const across = (random() + random() + random() - 1.5) * .34;
    const x = along * 300 - 30;
    const y = 160 - along * 170 + across * 150;
    const radius = 6 + random() * 20;
    const alpha = .012 + .03 * random();
    const kind = random();
    const tint = kind < .62 ? "70,150,175" : kind < .9 ? "120,140,190" : "200,130,120";
    const glow = pen.createRadialGradient(x, y, 0, x, y, radius);
    glow.addColorStop(0, `rgba(${tint},${alpha})`);
    glow.addColorStop(1, "rgba(0,0,0,0)");
    pen.fillStyle = glow;
    pen.fillRect(x - radius, y - radius, radius * 2, radius * 2);
  }
  return sheet;
}

function drawStar(pen, x, y, size, color) {
  pen.fillStyle = color;
  pen.globalAlpha = Math.min(1, size);
  pen.beginPath();
  pen.arc(x, y, .35 + size * 1.05, 0, 7);
  pen.fill();
  if (size > 1.1) {
    const glow = pen.createRadialGradient(x, y, 0, x, y, size * 9);
    glow.addColorStop(0, color);
    glow.addColorStop(1, "rgba(0,0,0,0)");
    pen.globalAlpha = .3;
    pen.fillStyle = glow;
    pen.beginPath();
    pen.arc(x, y, size * 9, 0, 7);
    pen.fill();
  }
  pen.globalAlpha = 1;
}

function drawSky(pen, width, height, centerX, centerY, degree) {
  const night = pen.createLinearGradient(0, 0, 0, height);
  night.addColorStop(0, "#05080f");
  night.addColorStop(.6, "#0a1822");
  night.addColorStop(1, "#14303a");
  pen.fillStyle = night;
  pen.fillRect(0, 0, width, height);

  const random = seededRandom(7);
  pen.globalCompositeOperation = "lighter";
  pen.imageSmoothingQuality = "high";
  pen.drawImage(drawDust(random), 0, 0, width, height);
  const tints = ["#cfe9f5", "#ffffff", "#bcd6ff", "#ffe3c8"];
  for (let index = 0; index < width * height / 1500; index += 1) {
    drawStar(
      pen, random() * width, random() * height,
      .12 + random() ** 6 * .95, tints[Math.floor(random() * tints.length)],
    );
  }
  for (const [hours, degrees, size, color] of ORION_STARS) {
    drawStar(pen, centerX - (hours - 5.6) * 15 * degree, centerY - degrees * degree, size, color);
  }
  pen.globalCompositeOperation = "source-over";

  for (const [base, rise, color] of [[.90, .07, "#0c1a21"], [.955, .05, "#070e13"]]) {
    pen.fillStyle = color;
    pen.beginPath();
    pen.moveTo(0, height);
    let wander = 0;
    for (let x = 0; x <= width + 7; x += 7) {
      wander = (wander + (random() - .5) * .35) * .985;
      const hill = .5 + .5 * Math.sin(x / width * 9 + base * 40);
      pen.lineTo(x, height * (base - rise * hill - wander * .012));
    }
    pen.lineTo(width, height);
    pen.fill();
  }
}

function drawDome(pen, width, height, centerX) {
  const low = Math.min(width * .27, 430);
  const high = low * .6;
  const edge = (side, offset = 0) => {
    const path = new Path2D();
    path.moveTo(centerX + side * (low + offset), height);
    path.quadraticCurveTo(
      centerX + side * (low * .96 + offset * .9), height * .42,
      centerX + side * (high + offset * .5), 0,
    );
    return path;
  };
  for (const side of [-1, 1]) {
    const wall = new Path2D(edge(side));
    const far = side < 0 ? 0 : width;
    wall.lineTo(far, 0);
    wall.lineTo(far, height);
    wall.closePath();
    const shade = pen.createLinearGradient(centerX + side * high, 0, centerX + side * (low + 420), 0);
    shade.addColorStop(0, "#1c2328");
    shade.addColorStop(.4, "#14181b");
    shade.addColorStop(1, "#101316");
    pen.fillStyle = shade;
    pen.fill(wall);

    pen.save();
    pen.clip(wall);
    pen.strokeStyle = "#2b343a";
    pen.lineWidth = 1.5;
    for (let rib = 1; rib < 14; rib += 1) pen.stroke(edge(side, rib * 84));
    for (const level of [.16, .46, .76]) {
      pen.beginPath();
      pen.moveTo(centerX + side * high * .9, height * (level + .05));
      pen.quadraticCurveTo(centerX + side * (low + 260), height * (level - .03), far, height * (level + .03));
      pen.stroke();
    }
    pen.restore();
    pen.strokeStyle = "#47798a";
    pen.lineWidth = 2.5;
    pen.stroke(edge(side));
  }
}

// Redraws whenever the window changes size. `anchor` is the element the sky is
// centered on, so Orion stands in the opening with his constellation beside him,
// clear of his face and of the words under it.
export function installObservatorySky(canvas, anchor) {
  const pen = canvas?.getContext?.("2d");
  if (!pen) return { redraw() {}, shift() {} };
  let drawn = "";

  function redraw() {
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!width || !height) return;
    const own = canvas.getBoundingClientRect();
    const box = anchor?.getBoundingClientRect();
    const centerX = box?.width ? box.left + box.width / 2 - own.left : width / 2;
    const centerY = box?.width ? box.top + box.height / 2 - own.top : height * .25;
    const key = [width, height, Math.round(centerX), Math.round(centerY)].join();
    if (key === drawn) return;
    drawn = key;
    const sharp = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * sharp);
    canvas.height = Math.round(height * sharp);
    pen.setTransform(sharp, 0, 0, sharp, 0, 0);
    const size = box?.height || 296;
    drawSky(pen, width, height, centerX + Math.min(size * .74, width * .31), centerY - size * .03, size / 21);
    if (width > 860) drawDome(pen, width, height, centerX);
  }

  new ResizeObserver(redraw).observe(canvas);
  redraw();
  return {
    redraw,
    shift(x, y) {
      canvas.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
    },
  };
}
