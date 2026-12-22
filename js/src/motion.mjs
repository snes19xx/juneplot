// How a chart arrives, from section 12.2 of the June design language: calm, no overshoot except dots.
const CALM = "cubic-bezier(0.2, 0.7, 0.2, 1)";
const DRAW = "cubic-bezier(0.4, 0, 0.2, 1)";
const POP = "cubic-bezier(0.3, 1.4, 0.5, 1)";
const waiting = new Set();

/** Collects the moves of one chart while it is drawn; start is its delay in seconds. */
export function motion(start = 0) {
  const moves = [];
  const add = (el, frames, seconds, delay, easing) => moves.push([el.node(), frames,
    { duration: seconds * 1000, delay: (start + delay) * 1000, easing, fill: "both" }]);
  return {
    moves,
    /** Scale up from (x, y) along one axis, or both. */
    grow(el, axis, x, y, delay, seconds = 0.75) {
      const transformOrigin = `${x}px ${y}px`;
      add(el, [{ transform: `scale${axis}(0)`, transformOrigin }, { transform: `scale${axis}(1)`, transformOrigin }], seconds, delay, CALM);
    },
    /** Draw a path from its first point to its last. */
    draw(el, delay, seconds = 0.9) {
      el.attr("pathLength", 1);
      add(el, [{ strokeDasharray: "1 1", strokeDashoffset: 1 }, { strokeDasharray: "1 1", strokeDashoffset: 0 }], seconds, delay, DRAW);
    },
    /** A dot that rides the end of a line as it draws, then leaves. */
    ride(el, points, delay, seconds = 0.9) {
      const far = [0];
      points.slice(1).forEach(([x, y], i) => far.push(far[i] + Math.hypot(x - points[i][0], y - points[i][1])));
      const total = far.at(-1) || 1;
      el.attr("class", "june-tip").attr("opacity", 0);
      add(el, points.map(([x, y], i) => ({ transform: `translate(${x}px, ${y}px)`, offset: far[i] / total })), seconds, delay, DRAW);
      add(el, [{ opacity: 0, offset: 0 }, { opacity: 1, offset: 0.08 }, { opacity: 1, offset: 0.7 }, { opacity: 0, offset: 1 }], seconds * 1.4,
        delay, "linear");
    },
    pop(el, x, y, delay) {
      const transformOrigin = `${x}px ${y}px`;
      add(el, [{ transform: "scale(0)", transformOrigin }, { transform: "scale(1)", transformOrigin }], 0.45, delay, POP);
    },
    /** Fade in from (dx, dy) away. */
    fade(el, delay, dx = 0, dy = 0, seconds = 0.35) {
      if (el) add(el, [{ opacity: 0, translate: `${dx}px ${dy}px` }, { translate: "0px 0px" }], seconds, delay, CALM);
    },
  };
}

export const still = { moves: [], grow() {}, draw() {}, ride() {}, pop() {}, fade() {} };

const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

function hold(moves) {
  return moves.map(([el, frames, timing]) => {
    const a = el.animate(frames, timing);
    a.pause();
    return a;
  });
}

/** Hold the chart at its first frame and play it once, when a third of it is in view. */
export function onView(node, moves) {
  if (!moves.length || reduced()) return;
  let held = hold(moves);
  const finish = () => {
    held.forEach((a) => a.cancel());
    held = [];
    waiting.delete(finish);
  };
  const play = () => {
    held.forEach((a) => a.play());
    Promise.all(held.map((a) => a.finished)).then(finish, () => {});
  };
  waiting.add(finish);
  const seen = new IntersectionObserver((entries) => {
    if (!entries.some((e) => e.isIntersecting)) return;
    seen.disconnect();
    play();
  }, { threshold: 0.3 });
  seen.observe(node);
  node.june.replay = () => {
    seen.disconnect();
    finish();
    if (reduced()) return;
    held = hold(moves);
    waiting.add(finish);
    play();
  };
}

// a printed page shows every chart grown
globalThis.addEventListener?.("beforeprint", () => waiting.forEach((finish) => finish()));
