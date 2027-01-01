// How Orion moves, tested without a browser or a clock.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const context = vm.createContext({ module: { exports: {} } });
const source = fs.readFileSync(path.join(__dirname, '../static/living-face-motion.js'), 'utf8')
  .replaceAll('export function ', 'function ').replaceAll('export const ', 'const ');
vm.runInContext(`${source}\nmodule.exports = { createFaceMotion, faceModeFor, FACE_MODES };`, context);
const { createFaceMotion, faceModeFor, FACE_MODES } = context.module.exports;

const DT = 1 / 60;
const QUESTION = [.9, -.1];
function seeded(seed) { let v = seed; return () => (v = (v * 16807) % 2147483647) / 2147483647; }
function face(mode = 'rest', seed = 11) {
  const motion = createFaceMotion({
    random: seeded(seed), place: name => ({ chat: [0, -.8], work: [.8, .3], question: QUESTION })[name],
  });
  motion.setMode(mode);
  return motion;
}
function run(motion, seconds, each = () => {}) {
  let pose;
  for (let i = 0; i < seconds * 60; i += 1) { pose = motion.step(DT); each(pose, i); }
  return pose;
}

test('each real state has one behavior and an unknown state never looks busy', () => {
  const expected = {
    READY: 'rest', LINKING: 'rest', THINKING: 'think', FINALIZING: 'think', ACTING: 'work', WAITING: 'wait',
    STOPPING: 'trouble', DEGRADED: 'trouble', ERROR: 'trouble', OFFLINE: 'sleep',
  };
  for (const [state, mode] of Object.entries(expected)) assert.equal(faceModeFor(state), mode, state);
  for (const odd of ['', null, undefined, 'PARTY', 'constructor']) assert.equal(faceModeFor(odd), 'rest');
  const core = fs.readFileSync(path.join(__dirname, '../static/core-state.js'), 'utf8');
  const known = core.match(/KNOWN_STATES = new Set\(\[([^\]]+)/)[1].match(/[A-Z]+/g);
  assert.deepEqual(known.sort(), Object.keys(expected).sort());
});

test('at rest he looks around and blinks often enough to notice', () => {
  let looks = 0, blinks = 0, from = [0, 0], closed = false;
  run(face(), 120, pose => {
    if (Math.hypot(pose.gaze[0] - from[0], pose.gaze[1] - from[1]) > .1) { looks += 1; from = pose.gaze; }
    if (pose.open < .1 && !closed) blinks += 1;
    closed = pose.open < .1;
  });
  assert.ok(looks / 2 >= 12 && looks / 2 <= 34, `looks a minute: ${looks / 2}`);
  assert.ok(blinks / 2 >= 10 && blinks / 2 <= 36, `blinks a minute: ${blinks / 2}`);
});

test('eyes arrive before the head, then the head catches up', () => {
  const motion = face('wait');
  motion.attend(QUESTION, 5);
  const early = run(motion, .2);
  assert.ok(early.eye[0] > .6, `eyes ${early.eye[0]}`);
  assert.ok(early.yaw < .15, `head ${early.yaw}`);
  const late = run(motion, 1.5);
  assert.ok(late.yaw > .3, `head ${late.yaw}`);
  assert.ok(late.eye[0] < early.eye[0]);
});

test('waiting for an answer, he looks at both the question and you', () => {
  let question = 0, you = 0;
  run(face('wait'), 30, pose => {
    if (pose.gaze[0] > .7) question += 1;
    if (Math.abs(pose.gaze[0]) < .1) you += 1;
  });
  assert.ok(question > 300 && you > 300, `${question} ${you}`);
});

test('asleep, his eyes close and nothing draws him out', () => {
  const motion = face('sleep');
  assert.ok(run(motion, 5).open < .02);
  assert.equal(motion.attend(QUESTION, 3), false);
  assert.equal(motion.greet(), false);
  motion.speak();
  let open = 0, mouth = 0;
  run(motion, 20, pose => { open = Math.max(open, pose.open); mouth = Math.max(mouth, pose.mouth); });
  assert.ok(open < .02 && mouth < .02);
  motion.setMode('rest');
  let awake = 0;
  run(motion, 2, pose => { awake = Math.max(awake, pose.open); });
  assert.ok(awake > .9);
  let closed = 0;
  run(motion, 10, pose => { if (pose.open < .1) closed += 1; });
  assert.ok(closed > 0, 'he blinks again after waking');
});

test('his mouth moves only while words arrive', () => {
  const motion = face('talk');
  assert.ok(run(motion, 2).mouth < .01);
  let moved = 0;
  run(motion, 1, pose => { motion.speak(); moved = Math.max(moved, pose.mouth); });
  assert.ok(moved > .3);
  assert.ok(run(motion, 1.5).mouth < .01);
});

test('a place that is not on screen sends his eyes back to you', () => {
  const motion = createFaceMotion({ random: seeded(5), place: () => null });
  motion.setMode('wait');
  run(motion, 20, pose => assert.ok(Math.abs(pose.gaze[0]) < .1));
  assert.equal(motion.attend(null, 2), false);
});

test('reduced motion gives one complete, repeatable pose for each state', () => {
  const poses = Object.keys(FACE_MODES).map(mode => {
    const one = face(mode).settle(), two = face(mode, 99).settle();
    const { time: _a, ...first } = one, { time: _b, ...second } = two;
    assert.deepEqual(first, second, mode);
    assert.equal(one.mouth, 0);
    return JSON.stringify({ ...first, mode: '' });
  });
  assert.equal(new Set(poses).size, poses.length);
});

test('movement stays within bounds for a long time in every state', () => {
  for (const mode of Object.keys(FACE_MODES)) {
    run(face(mode, 3), 240, pose => {
      for (const value of [pose.yaw, pose.pitch, pose.roll, pose.open, pose.glow, pose.mouth, ...pose.eye, ...pose.brow]) {
        assert.ok(Number.isFinite(value), mode);
      }
      assert.ok(Math.abs(pose.yaw) < .6 && Math.abs(pose.pitch) < .5 && Math.abs(pose.roll) < .3, mode);
      assert.ok(pose.open >= 0 && pose.open < 1.3, mode);
    });
  }
});
