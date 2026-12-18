(function () {
  const canvas = document.getElementById("auth-snow-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const prefersReduced =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  let w = 0;
  let h = 0;
  let pointerX = 0;

  function resize() {
    const parent = canvas.parentElement;
    w = canvas.width = (parent ? parent.clientWidth : window.innerWidth) || window.innerWidth;
    h = canvas.height = (parent ? parent.clientHeight : window.innerHeight) || window.innerHeight;
  }
  resize();
  window.addEventListener("resize", resize);
  window.addEventListener(
    "pointermove",
    (e) => {
      pointerX = (e.clientX / Math.max(1, window.innerWidth) - 0.5) * 1.4;
    },
    { passive: true }
  );

  const count = 105;
  const particles = Array.from({ length: count }, (_, idx) => {
    const tone = idx % 6 === 0 ? "cyan" : idx % 5 === 0 ? "gold" : idx % 9 === 0 ? "rose" : "snow";
    const depth = 0.4 + Math.random() * 0.9;
    return {
      x: Math.random() * w,
      y: Math.random() * h,
      r: tone === "snow" ? 1.4 + depth * 2.5 : 2 + Math.random() * 2.4,
      vy: (0.45 + depth * 0.95) * (tone === "snow" ? 1 : 0.6),
      vx: (Math.random() - 0.5) * 0.35,
      phase: Math.random() * Math.PI * 2,
      alpha: tone === "snow" ? 0.3 + depth * 0.5 : 0.45 + Math.random() * 0.45,
      depth,
      tone,
    };
  });

  function colorFor(tone, a) {
    if (tone === "cyan") return `rgba(94, 234, 212, ${a})`;
    if (tone === "gold") return `rgba(253, 230, 138, ${a})`;
    if (tone === "rose") return `rgba(251, 113, 133, ${a})`;
    return `rgba(244, 246, 255, ${a})`;
  }

  function drawStatic() {
    ctx.clearRect(0, 0, w, h);
    particles.forEach((p) => {
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fillStyle = colorFor(p.tone, p.alpha.toFixed(2));
      ctx.fill();
    });
  }

  if (prefersReduced) {
    drawStatic();
    return;
  }

  let t = 0;
  function tick() {
    t += 0.016;
    ctx.clearRect(0, 0, w, h);
    for (let i = 0; i < particles.length; i++) {
      const p = particles[i];
      p.y += p.vy;
      p.x += p.vx + Math.sin(t * 1.1 + p.phase) * 0.32 + pointerX * p.depth * 0.35;
      if (p.y > h + 10) {
        p.y = -10;
        p.x = Math.random() * w;
      }
      if (p.x > w + 10) p.x = -10;
      if (p.x < -10) p.x = w + 10;

      const glowAlpha =
        p.tone !== "snow"
          ? p.alpha * (0.65 + 0.35 * Math.sin(t * 2.5 + p.phase))
          : p.alpha;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fillStyle = colorFor(p.tone, glowAlpha.toFixed(2));
      ctx.fill();
    }
    requestAnimationFrame(tick);
  }
  tick();
})();
