// v2 posture thresholds from recordings, in the browser (posture.html). Same method as analyze.py analyse_posture():
// frames of the tilted segments against the upright ones, a grid search over the shoulder line and head tilt
// thresholds, leaving one recording out, then the answer-level guide cuts on the segment summaries.
// Works on recordings from record.html (calib-*.json) and posture.html (posture-*.json) alike.

import { baseline, isTilted } from "./features.js";

// the person sits up straight in these (only the gaze moves) ...
export const UPRIGHT = ["front_still", "front_talk", "look_down", "look_side", "look_up", "eyes_only"];
// ... and tilts in these: "tilt" leans the body (record.html, posture.html), "head_tilt" tilts only the head (posture.html)
export const TILTED = ["tilt", "head_tilt"];
export const LABELS = [...UPRIGHT, ...TILTED];

const steps = (from, to, step) => Array.from({ length: Math.round((to - from) / step) + 1 }, (_, i) => +(from + i * step).toFixed(2));
export const GRID = {
  shoulder: steps(1, 10, 0.5), head_frame: steps(2, 30, 1), tilted_share: steps(0.05, 0.95, 0.05),
};

const median = xs => { const s = [...xs].sort((a, b) => a - b); return s.length ? s[Math.floor(s.length / 2)] : null; };
const r3 = x => (x === null || Number.isNaN(x) ? null : +x.toFixed(3));

// each recording's baseline is its front_still segment, as in the service's face guide
export function prepare(recs) {
  for (const r of recs) r.base = baseline(r.frames.filter(f => f.label === "front_still"));
  return recs.filter(r => r.base && r.base.roll !== undefined);
}

function rows(recs, skip = -1) {
  const out = [];
  recs.forEach((r, i) => {
    if (i === skip) return;
    for (const f of r.frames) {
      if (!f.pose || !LABELS.includes(f.label)) continue;
      out.push({ tilted: TILTED.includes(f.label), s: Math.abs(f.tilt), h: f.face ? Math.abs(f.roll - r.base.roll) : -Infinity, rec: i });
    }
  });
  return out;
}

// [balanced accuracy, upright frames kept upright, tilted frames caught]; null where a side has no frames
function scores(rs, t) {
  let up = 0, kept = 0, tl = 0, caught = 0;
  for (const x of rs) {
    const pred = x.s > t.shoulder || x.h > t.head_frame;
    if (x.tilted) { tl++; if (pred) caught++; } else { up++; if (!pred) kept++; }
  }
  const k = up ? kept / up : null, c = tl ? caught / tl : null;
  return [k === null || c === null ? null : (k + c) / 2, k, c];
}

// best balanced accuracy; ties keep the first, i.e. the smallest shoulder then the smallest head (as analyze.py)
function search(rs) {
  let best = null;
  for (const shoulder of GRID.shoulder) for (const head_frame of GRID.head_frame) {
    const t = { shoulder, head_frame }, sc = scores(rs, t);
    if (best === null || sc[0] > best.sc[0] + 1e-12) best = { t, sc };
  }
  return best;
}

// one row per recording x segment: what summarize() would send if the segment were one answer
export function segments(recs, t) {
  const out = [];
  for (const r of recs) for (const label of LABELS) {
    const posed = r.frames.filter(f => f.label === label && f.pose);
    if (!posed.length) continue;
    const heads = posed.filter(f => f.face).map(f => Math.abs(f.roll - r.base.roll));
    out.push({
      recording: r.name, segment: label, upright: UPRIGHT.includes(label), frames: posed.length,
      shoulder_tilt_deg: +median(posed.map(f => Math.abs(f.tilt))).toFixed(2),
      head_tilt_deg: heads.length ? +median(heads).toFixed(2) : null,
      tilted_ratio: +(posed.filter(f => isTilted(f, t, r.base)).length / posed.length).toFixed(3),
    });
  }
  return out;
}

// answer-level cut on one value; equally good cuts form a range and the middle one is taken
function cut(segs, key, grid) {
  const neg = segs.filter(x => x.upright && x[key] !== null).map(x => x[key]);
  const pos = segs.filter(x => !x.upright && x[key] !== null).map(x => x[key]);
  if (!neg.length || !pos.length) return null;
  const acc = grid.map(c => [(neg.filter(v => v <= c).length / neg.length + pos.filter(v => v > c).length / pos.length) / 2, c]);
  const top = Math.max(...acc.map(a => a[0]));
  const best = acc.filter(a => a[0] >= top - 1e-12).map(a => a[1]);
  return { cut: best[Math.floor(best.length / 2)], balanced: r3(top), tied_from: best[0], tied_to: best[best.length - 1],
    upright_max: Math.max(...neg), tilt_min: Math.min(...pos) };
}

// v1's answer rule on the shoulder median: the cut that best separates front_still from the tilt segment (analyze.py tilt_cut)
function shoulderCut(recs) {
  const neg = [], pos = [];
  for (const r of recs) for (const f of r.frames) {
    if (!f.pose) continue;
    if (f.label === "front_still") neg.push(Math.abs(f.tilt));
    if (f.label === "tilt") pos.push(Math.abs(f.tilt));
  }
  if (!neg.length || !pos.length) return null;
  let best = null;
  for (let c = 1; c <= 20.001; c += 0.5) {
    const acc = (neg.filter(v => v <= c).length / neg.length + pos.filter(v => v > c).length / pos.length) / 2;
    if (best === null || acc > best[1]) best = [+c.toFixed(1), acc];
  }
  return best[0];
}

// the proposal: frame thresholds, guide cuts, accuracy and the leave-one-out check
export function analyse(recs) {
  const all = rows(recs);
  const found = search(all);
  if (found.sc[0] === null) return null;   // needs both upright and tilted frames
  const loo = recs.map((r, i) => {
    const ti = search(rows(recs, i)).t;
    const sc = scores(all.filter(x => x.rec === i), ti);
    return { recording: r.name, t_shoulder: ti.shoulder, t_head_frame: ti.head_frame, balanced: r3(sc[0]), upright_kept: r3(sc[1]), tilt_caught: r3(sc[2]) };
  });
  const segs = segments(recs, found.t);
  // no answer rule on the head tilt median: looking aside tilts the head too, and with the posture.html recordings the
  // medians of the upright and the tilted segments overlapped (README 6번); the head counts through the tilted share
  const cuts = { tilted_share: cut(segs, "tilted_ratio", GRID.tilted_share) };
  return {
    thresholds: { ...found.t, shoulder_deg: shoulderCut(recs), tilted_share: cuts.tilted_share?.cut ?? null },
    accuracy: { balanced: r3(found.sc[0]), upright_kept: r3(found.sc[1]), tilt_caught: r3(found.sc[2]) },
    loo, cuts,
  };
}

// any thresholds t = {shoulder, head_frame, shoulder_deg, tilted_share}: frame accuracy and, per segment, the posture
// guide an answer like it would get (same order as guide.ts: the shoulder median, then the tilted share)
export function evaluate(recs, t) {
  const all = rows(recs);
  const by = recs.map((r, i) => {
    const sc = scores(all.filter(x => x.rec === i), t);
    return { recording: r.name, balanced: r3(sc[0]), upright_kept: r3(sc[1]), tilt_caught: r3(sc[2]) };
  });
  const sc = scores(all, t);
  const segs = segments(recs, t).map(x => ({
    ...x,
    guide: x.shoulder_tilt_deg > t.shoulder_deg ? "어깨" : x.tilted_ratio > t.tilted_share ? "기운 시간" : "",
  }));
  return { accuracy: { balanced: r3(sc[0]), upright_kept: r3(sc[1]), tilt_caught: r3(sc[2]) }, by, segments: segs };
}
