"use strict";

// How Orion moves. This file decides where he looks, when he blinks and what
// his face does. It draws nothing and reads nothing from the page, so it can be
// tested without a browser.
//
// Directions are [x, y] from -1 to 1: x is the viewer's right, y is up.

const YOU = Object.freeze([0, 0]);

// look: [place, how often]. A place is a direction or the name of something on
// the page ("chat", "work", "question") that the caller turns into a direction.
export const FACE_MODES = Object.freeze({
  rest: {
    look: [[YOU, 4.5], [[-.8, .45], 1], ["chat", 1.4], [[-.45, -.35], 1], [[.35, .6], .9]],
    hold: [1.2, 3.1], blink: [2.4, 5.5],
    open: 1, brow: 0, frown: 0, low: .08, smile: .25, tilt: 0, glow: .9,
  },
  listen: {
    look: [[YOU, 7], [[.12, -.1], 1.4], [[-.14, .05], 1.4]],
    hold: [1.4, 3], blink: [3, 6],
    open: 1.1, brow: .55, frown: 0, low: .05, smile: .35, tilt: .13, glow: 1.1, nod: true, lean: .05,
  },
  think: {
    look: [[[-.75, .8], 3], [[.55, .85], 2], [[-.25, .95], 1], [YOU, .8]],
    hold: [1.2, 2.8], blink: [2.2, 4.5],
    open: .86, brow: -.1, frown: .6, low: .18, smile: 0, tilt: -.07, glow: 1, pulse: true,
  },
  work: {
    look: [["work", 1]], read: true,
    hold: [.25, .4], blink: [4, 8],
    open: .82, brow: 0, frown: .45, low: .2, smile: 0, tilt: .04, glow: 1.1,
  },
  talk: {
    look: [[YOU, 6], [[-.45, .3], 1.3], ["chat", 1.5], [[.3, -.3], 1]],
    hold: [1.1, 2.6], blink: [1.5, 3.4],
    open: 1, brow: .2, frown: 0, low: .14, smile: .5, tilt: 0, glow: 1,
  },
  wait: {
    look: [["question", 3], [YOU, 3]], turns: true,
    hold: [1.6, 2.6], blink: [2.4, 5],
    open: 1.06, brow: .7, frown: 0, low: .04, smile: .1, tilt: .06, glow: 1,
  },
  trouble: {
    look: [[YOU, 4], ["chat", 1.5], [[-.3, -.45], 1]],
    hold: [1.6, 3.4], blink: [2.6, 5],
    open: .92, brow: .35, frown: .7, low: .12, smile: -.25, tilt: -.05, glow: .7,
  },
  sleep: {
    look: [[[0, -.35], 1]],
    hold: [5, 9], blink: [90, 99],
    open: 0, brow: -.1, frown: 0, low: 0, smile: .2, tilt: .08, glow: .4,
  },
});

// Orion's real state decides what he is doing. An unknown state rests; it never
// invents activity.
const MODE_FOR_STATE = Object.freeze({
  READY: "rest",
  LINKING: "rest",
  THINKING: "think",
  FINALIZING: "think",
  ACTING: "work",
  WAITING: "wait",
  STOPPING: "trouble",
  DEGRADED: "trouble",
  ERROR: "trouble",
  OFFLINE: "sleep",
});

export function faceModeFor(coreState) {
  return MODE_FOR_STATE[String(coreState || "").trim().toUpperCase()] || "rest";
}

const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
const HEAD_SHARE = .62;

export function createFaceMotion({
  random = Math.random,
  place = () => null,
} = {}) {
  const between = (low, high) => low + random() * (high - low);
  const ease = (value, target, rate, dt) => value + (target - value) * (1 - Math.exp(-dt * rate));

  let time = 0;
  let modeName = "rest";
  let mode = FACE_MODES.rest;
  const gaze = { x: 0, y: 0 };
  const eye = { x: 0, y: 0, fromX: 0, fromY: 0, progress: 1, duration: .05 };
  const head = { x: 0, y: 0, roll: 0, vx: 0, vy: 0, vroll: 0, goalX: 0, goalY: 0, turnAt: 0 };
  const pose = {
    open: 1, browLeft: 0, browRight: 0, frown: 0, low: .1, smile: .2,
    glow: .9, mouth: 0, lean: 0,
  };
  let nextLook = 0;
  let nextBlink = 2;
  let lastChoice = -1;
  let blink = -1;
  let blinkLength = .24;
  let blinkAgain = false;
  let focus = null;
  let focusUntil = 0;
  let quirk = 0;
  let beat = 0;
  let greeting = 0;
  let speakingUntil = 0;
  let readLine = 0;
  let readColumn = 0;
  let lid = 1;

  function startBlink(length) {
    blink = 0;
    blinkLength = length || between(.2, .28);
    blinkAgain = random() < .14;
  }

  // The eyes jump first. The head follows a moment later.
  function lookToward(x, y) {
    const distance = Math.hypot(x - gaze.x, y - gaze.y);
    if (distance < .01) return;
    gaze.x = x;
    gaze.y = y;
    eye.fromX = eye.x;
    eye.fromY = eye.y;
    eye.progress = 0;
    eye.duration = .045 + distance * .055;
    head.turnAt = time + (distance > .25 ? .07 : .3);
    if (distance > .55 && blink < 0 && mode.open > 0 && random() < .65) startBlink(.2);
  }

  const resolve = (spot) => (typeof spot === "string" ? place(spot) : spot);

  function choose() {
    const options = mode.look;
    if (mode.turns) {
      lastChoice = (lastChoice + 1) % options.length;
      return resolve(options[lastChoice][0]) || YOU;
    }
    const weight = (index) => options[index][1] * (index === lastChoice ? .35 : 1);
    let left = options.reduce((sum, _option, index) => sum + weight(index), 0) * random();
    for (let index = 0; index < options.length; index += 1) {
      left -= weight(index);
      if (left <= 0) {
        lastChoice = index;
        return resolve(options[index][0]) || YOU;
      }
    }
    return YOU;
  }

  function pickNextLook() {
    if (mode.read && random() > .06) {
      const spot = resolve(mode.look[0][0]) || [.7, .1];
      readColumn += 1;
      if (readColumn > 4) {
        readColumn = 0;
        readLine = (readLine + 1) % 4;
      }
      lookToward(
        clamp(spot[0] - .16 + readColumn * .075, -1, 1),
        clamp(spot[1] + .16 - readLine * .11, -1, 1),
      );
      nextLook = time + between(.18, .34);
    } else {
      const spot = mode.read ? YOU : choose();
      lookToward(spot[0] + between(-.05, .05), spot[1] + between(-.05, .05));
      nextLook = time + between(...mode.hold) * (spot === YOU ? 1.25 : 1);
    }
    quirk = random() < .3 ? between(.2, .7) * (random() < .5 ? -1 : 1) : 0;
  }

  function stepLids(dt) {
    if (blink < 0 && time > nextBlink && mode.open > 0) startBlink();
    if (blink < 0) return 1;
    blink += dt / blinkLength;
    if (blink >= 1) {
      blink = -1;
      nextBlink = blinkAgain ? time + .1 : time + between(...mode.blink);
      blinkAgain = false;
      return 1;
    }
    if (blink < .34) return 1 - blink / .34;
    return blink < .46 ? 0 : (blink - .46) / .54;
  }

  function step(dt) {
    time += dt;

    if (mode.open > 0 && focus && time < focusUntil) {
      lookToward(focus[0], focus[1]);
      nextLook = time + .5;
    } else if (time > nextLook) {
      pickNextLook();
    }

    if (time > head.turnAt) {
      head.goalX = gaze.x * HEAD_SHARE;
      head.goalY = gaze.y * HEAD_SHARE;
    }
    const pull = 46;
    const drag = 2 * Math.sqrt(pull) * .92;
    head.vx += ((head.goalX - head.x) * pull - head.vx * drag) * dt;
    head.vy += ((head.goalY - head.y) * pull - head.vy * drag) * dt;
    head.x += head.vx * dt;
    head.y += head.vy * dt;
    const roll = mode.tilt - head.x * .05 + Math.sin(time * .23) * .014;
    head.vroll += ((roll - head.roll) * 18 - head.vroll * 8) * dt;
    head.roll += head.vroll * dt;

    // The eyes cover whatever the head has not turned yet.
    eye.progress = Math.min(1, eye.progress + dt / eye.duration);
    const travel = eye.progress * eye.progress * (3 - 2 * eye.progress);
    const settled = eye.progress === 1 ? Math.sin(time * 2.1) * Math.sin(time * 3.7) * .018 : 0;
    eye.x = eye.fromX + (gaze.x - head.x - eye.fromX) * travel + settled;
    eye.y = eye.fromY + (gaze.y - head.y - eye.fromY) * travel;

    lid = stepLids(dt);

    let mouth = 0;
    if (time < speakingUntil) {
      mouth = Math.pow(Math.abs(Math.sin(time * 9.2) * Math.sin(time * 5.3 + 1)), .7) * .95;
      if (random() < dt * 1.2) beat = 1;
    }

    beat = ease(beat, 0, 5, dt);
    greeting = ease(greeting, 0, 1.1, dt);
    const upward = gaze.y > .3 ? gaze.y * .35 : 0;
    const downward = gaze.y < -.2 ? -gaze.y * .16 : 0;
    const brow = mode.brow + upward + beat * .7 + greeting * .8;
    pose.open = ease(pose.open, mode.open ? mode.open - downward + greeting * .12 : 0, mode.open ? 9 : 1.6, dt);
    pose.browLeft = ease(pose.browLeft, brow + Math.max(0, quirk), 7, dt);
    pose.browRight = ease(pose.browRight, brow + Math.max(0, -quirk), 7, dt);
    pose.frown = ease(pose.frown, mode.frown, 5, dt);
    pose.low = ease(pose.low, mode.low + greeting * .35, 6, dt);
    pose.smile = ease(pose.smile, mode.smile + greeting * .9, 5, dt);
    pose.glow = ease(pose.glow, mode.glow + (mode.pulse ? Math.sin(time * 2.6) * .22 : 0), 6, dt);
    pose.mouth = ease(pose.mouth, mouth, 24, dt);
    pose.lean = ease(pose.lean, mode.lean || 0, 4, dt);
    return snapshot();
  }

  function snapshot() {
    const asleep = mode.open === 0;
    const breath = Math.sin(time * (asleep ? .9 : 1.35)) * .012;
    const nod = mode.nod ? Math.max(0, Math.sin(time * 1.1)) * Math.sin(time * 5) * .035 : 0;
    return {
      time,
      mode: modeName,
      blinking: blink >= 0,
      gaze: [gaze.x, gaze.y],
      yaw: head.x * .62,
      pitch: -head.y * .42 + breath + nod + beat * .07 + (asleep ? .1 : 0) - pose.lean * .6,
      roll: head.roll,
      eye: [clamp(eye.x * 1.5, -1.15, 1.15), clamp(eye.y * 1.3, -1, 1)],
      open: pose.open * lid,
      brow: [pose.browLeft, pose.browRight],
      frown: pose.frown,
      low: pose.low,
      smile: pose.smile,
      glow: pose.glow,
      mouth: pose.mouth,
      pupil: 1 + (mode.nod ? .35 : 0) + greeting * .5,
    };
  }

  // One still, complete pose per mode, for people who ask for reduced motion.
  function settle() {
    const spot = resolve(mode.look[0][0]) || YOU;
    gaze.x = spot[0];
    gaze.y = spot[1];
    head.goalX = head.x = gaze.x * HEAD_SHARE;
    head.goalY = head.y = gaze.y * HEAD_SHARE;
    head.vx = head.vy = head.vroll = 0;
    head.roll = mode.tilt;
    eye.x = gaze.x - head.x;
    eye.y = gaze.y - head.y;
    eye.progress = 1;
    blink = -1;
    lid = 1;
    quirk = beat = greeting = 0;
    focus = null;
    speakingUntil = 0;
    Object.assign(pose, {
      open: mode.open, browLeft: mode.brow, browRight: mode.brow, frown: mode.frown,
      low: mode.low, smile: mode.smile, glow: mode.glow, mouth: 0, lean: mode.lean || 0,
    });
    return snapshot();
  }

  return {
    step,
    snapshot,
    settle,

    setMode(name) {
      const next = Object.hasOwn(FACE_MODES, name) ? name : "rest";
      if (next === modeName) return false;
      modeName = next;
      mode = FACE_MODES[next];
      lastChoice = -1;
      nextLook = time;
      nextBlink = Math.min(nextBlink, time + mode.blink[1]);
      readLine = readColumn = 0;
      if (mode.open === 0) focus = null;
      return true;
    },

    // Look at one thing for a while, ahead of his own choices.
    attend(direction, seconds) {
      if (!direction || mode.open === 0) return false;
      focus = [clamp(direction[0], -1, 1), clamp(direction[1], -1, 1)];
      focusUntil = time + seconds;
      return true;
    },

    release() {
      focus = null;
    },

    speak(seconds = .45) {
      if (mode.open > 0) speakingUntil = Math.max(speakingUntil, time + seconds);
    },

    greet() {
      if (mode.open === 0) return false;
      greeting = 1;
      focus = [0, 0];
      focusUntil = time + 2.5;
      startBlink(.22);
      return true;
    },
  };
}
