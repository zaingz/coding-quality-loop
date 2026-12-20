/*
  Proofmarks: the four verdict marks, animatable, shared by every scene.

    supported     ■  the box is filled         PM.fill
    contradicted  ⊠  the box is struck (red)   PM.strike
    unknown       □  the box is left empty     (nothing: empty is held)
    decision      ◇  the box turns 45° (blue)  PM.turn

  Geometry is the brand master (docs/brand/README.md): a 24-unit grid, outer edge 2..22,
  stroke 2.5. Every helper only adds tweens to the timeline you pass, at the time you pass,
  so any frame can be seeked on its own. Every fromTo uses immediateRender: false, so the
  starting look comes only from make()/setState() and a later tween never leaks backwards.

  Usage inside a scene script:
    const box = PM.make(el, { size: 56, state: "none", theme: "paper" });
    PM.draw(tl, box, 1.2);        // the empty box draws itself
    PM.fill(tl, box, 2.0);        // evidence fills it
*/
(function () {
  const THEMES = {
    paper: { ink: "#0B0E13", red: "#D9363E", blue: "#1B5FC1", fill: "#0B0E13" },
    graphite: { ink: "#E6E8EC", red: "#F87171", blue: "#7CC4FF", fill: "#E6E8EC" },
  };
  const SW = 2.5;
  const FRAME = "M3.25 3.25H20.75V20.75H3.25Z"; // clockwise from top-left
  const FRAME_LEN = 70;
  const X_LEN = 28.3;
  const XI = 2 + SW + SW / 2; // the X is clipped half a stroke inside the frame
  const DIAMOND_SCALE = 11.2 / 14.14; // a turned square shrinks to the brand diamond's size
  let uid = 0;

  function make(el, opts) {
    const o = Object.assign({ size: 56, state: "unk", theme: "paper" }, opts || {});
    const c = Object.assign({}, THEMES[o.theme] || THEMES.paper, o.colors || {});
    const id = "pmx" + uid++;
    el.innerHTML =
      `<svg class="pm" width="${o.size}" height="${o.size}" viewBox="0 0 24 24" style="overflow:visible;display:block">` +
      `<defs><clipPath id="${id}"><rect x="${XI}" y="${XI}" width="${24 - 2 * XI}" height="${24 - 2 * XI}"/></clipPath></defs>` +
      `<g class="pm-turn" style="transform-origin:12px 12px">` +
      `<rect class="pm-fill" x="3" y="3" width="18" height="18" fill="${c.fill}"/>` +
      `<path class="pm-frame" d="${FRAME}" fill="none" stroke="${c.ink}" stroke-width="${SW}" stroke-linejoin="miter"/>` +
      `<g clip-path="url(#${id})"><path class="pm-x1" d="M2 2L22 22" fill="none" stroke="${c.red}" stroke-width="${SW}"/>` +
      `<path class="pm-x2" d="M22 2L2 22" fill="none" stroke="${c.red}" stroke-width="${SW}"/></g>` +
      `</g></svg>`;
    const m = {
      el,
      c,
      svg: el.querySelector("svg"),
      turnG: el.querySelector(".pm-turn"),
      fillR: el.querySelector(".pm-fill"),
      frame: el.querySelector(".pm-frame"),
      x1: el.querySelector(".pm-x1"),
      x2: el.querySelector(".pm-x2"),
    };
    setState(m, o.state);
    return m;
  }

  // Paint a state with no animation (the starting look of a mark).
  function setState(m, s) {
    const drawn = s !== "none";
    gsap.set(m.frame, { strokeDasharray: drawn ? "none" : FRAME_LEN, strokeDashoffset: drawn ? 0 : FRAME_LEN, stroke: s === "con" ? m.c.red : s === "dec" ? m.c.blue : m.c.ink, strokeWidth: SW });
    gsap.set(m.fillR, { scaleY: s === "sup" ? 1 : 0, transformOrigin: "50% 100%" });
    gsap.set([m.x1, m.x2], { strokeDasharray: X_LEN, strokeDashoffset: s === "con" ? 0 : X_LEN });
    gsap.set(m.turnG, { rotation: s === "dec" ? 45 : 0, scale: s === "dec" ? DIAMOND_SCALE : 1, transformOrigin: "12px 12px" });
    if (s === "dec") gsap.set(m.frame, { strokeWidth: SW / DIAMOND_SCALE });
  }

  // Ink lands: the empty frame draws clockwise from the top-left corner.
  // While a frame draws it is a dash; once closed the dash is removed so the corner where the
  // path starts and ends gets a clean mitre instead of a notch.
  function draw(tl, m, at, dur) {
    const d = dur || 0.36;
    tl.set(m.frame, { strokeDasharray: FRAME_LEN }, at);
    tl.fromTo(m.frame, { strokeDashoffset: FRAME_LEN }, { strokeDashoffset: 0, duration: d, ease: "power2.inOut", immediateRender: false }, at);
    tl.set(m.frame, { strokeDasharray: "none" }, at + d);
  }
  function undraw(tl, m, at, dur) {
    tl.set(m.frame, { strokeDasharray: FRAME_LEN, strokeDashoffset: 0 }, at);
    tl.to(m.frame, { strokeDashoffset: -FRAME_LEN, duration: dur || 0.2, ease: "power3.in" }, at);
  }
  // Evidence fills it: ink rises from the bottom edge.
  function fill(tl, m, at, dur) {
    tl.fromTo(m.fillR, { scaleY: 0 }, { scaleY: 1, duration: dur || 0.32, ease: "power3.out", transformOrigin: "50% 100%", immediateRender: false }, at);
  }
  function drain(tl, m, at, dur) {
    tl.to(m.fillR, { scaleY: 0, duration: dur || 0.2, ease: "power3.in", transformOrigin: "50% 100%" }, at);
  }
  // Struck: the frame turns red and two held strokes draw corner to corner.
  function strike(tl, m, at, dur) {
    const d = dur || 0.14;
    tl.to(m.frame, { stroke: m.c.red, duration: 0.08, ease: "none" }, at);
    tl.fromTo(m.x1, { strokeDashoffset: X_LEN }, { strokeDashoffset: 0, duration: d, ease: "power4.out", immediateRender: false }, at);
    tl.fromTo(m.x2, { strokeDashoffset: X_LEN }, { strokeDashoffset: 0, duration: d, ease: "power4.out", immediateRender: false }, at + d * 0.6);
  }
  function unstrike(tl, m, at, dur) {
    const d = dur || 0.16;
    tl.to([m.x2, m.x1], { strokeDashoffset: -X_LEN, duration: d, ease: "power3.in", stagger: 0.04 }, at);
    tl.to(m.frame, { stroke: m.c.ink, duration: 0.12, ease: "none" }, at + d * 0.5);
  }
  // A person's call: the box turns 45° toward a person and becomes the blue diamond.
  function turn(tl, m, at, dur) {
    const d = dur || 0.46;
    tl.to(m.turnG, { rotation: 45, scale: DIAMOND_SCALE, duration: d, ease: "power3.inOut", transformOrigin: "12px 12px" }, at);
    tl.to(m.frame, { stroke: m.c.blue, strokeWidth: SW / DIAMOND_SCALE, duration: d, ease: "power2.inOut" }, at);
  }
  function unturn(tl, m, at, dur) {
    const d = dur || 0.3;
    tl.to(m.turnG, { rotation: 0, scale: 1, duration: d, ease: "power3.inOut", transformOrigin: "12px 12px" }, at);
    tl.to(m.frame, { stroke: m.c.ink, strokeWidth: SW, duration: d, ease: "power2.inOut" }, at);
  }

  window.PM = { make, setState, draw, undraw, fill, drain, strike, unstrike, turn, unturn, THEMES, DIAMOND_SCALE };
})();
