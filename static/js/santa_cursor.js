(function () {
  const isTouch =
    window.matchMedia && window.matchMedia("(pointer: coarse)").matches;
  const reducedMotion =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (isTouch || reducedMotion) return;

  // Hide default OS cursor over non-input areas so Santa IS the cursor
  const styleEl = document.createElement("style");
  styleEl.textContent = `
    body.santa-cursor-active,
    body.santa-cursor-active a,
    body.santa-cursor-active button {
      cursor: none !important;
    }
    body.santa-cursor-active input,
    body.santa-cursor-active textarea,
    body.santa-cursor-active select {
      cursor: text !important;
    }
    @keyframes santaSparkleFade {
      0% { transform: translate(-50%, -50%) scale(1) rotate(0deg); opacity: 0.95; }
      100% { transform: translate(-50%, -50%) translateY(14px) scale(0.2) rotate(90deg); opacity: 0; }
    }
  `;
  document.head.appendChild(styleEl);
  document.body.classList.add("santa-cursor-active");

  const santaEl = document.createElement("div");
  santaEl.setAttribute("aria-hidden", "true");
  santaEl.style.cssText =
    "position:fixed;top:0;left:0;width:36px;height:36px;pointer-events:none;z-index:99999;transform:translate(-100px,-100px);transition:opacity 150ms ease;will-change:transform;";
  santaEl.innerHTML = `
    <svg viewBox="0 0 48 48" width="36" height="36" fill="none" xmlns="http://www.w3.org/2000/svg" style="filter:drop-shadow(0 4px 8px rgba(0,0,0,0.45));">
      <!-- Santa Hat -->
      <path d="M12 22C13 11 23 6 33 10C37 11.5 40 15 41 18L35 20C33 16 28 14 23 15C18 16 15 19 14 22H12Z" fill="#B92B40"/>
      <circle cx="40" cy="18" r="4" fill="#FAF8F3"/>
      <rect x="10" y="19" width="24" height="5.5" rx="2.75" fill="#FAF8F3"/>
      <!-- Face -->
      <circle cx="22" cy="28" r="8.5" fill="#FFD9B8"/>
      <circle cx="19" cy="27" r="1.3" fill="#1F2937"/>
      <circle cx="25" cy="27" r="1.3" fill="#1F2937"/>
      <circle cx="22" cy="29.5" r="1.6" fill="#E05A6D"/>
      <!-- Rosy cheeks -->
      <circle cx="17" cy="29.5" r="1.5" fill="#F4A2A2" opacity="0.7"/>
      <circle cx="27" cy="29.5" r="1.5" fill="#F4A2A2" opacity="0.7"/>
      <!-- Beard & Mustache -->
      <path d="M12.5 29C12.5 36.5 16.8 42 22 42C27.2 42 31.5 36.5 31.5 29C29.5 31.5 25.5 32.5 22 32C18.5 32.5 14.5 31.5 12.5 29Z" fill="#FAF8F3"/>
      <path d="M16 31C18.5 30 20.5 31 22 32C23.5 31 25.5 30 28 31" stroke="#E5E0D5" stroke-width="1.2" stroke-linecap="round"/>
    </svg>
  `;
  document.body.appendChild(santaEl);

  let mouseX = -100;
  let mouseY = -100;
  let curX = -100;
  let curY = -100;
  let lastSparkleAt = 0;
  let visible = false;

  function spawnSparkle(x, y, burst) {
    const count = burst ? 6 : 1;
    for (let i = 0; i < count; i++) {
      const sp = document.createElement("span");
      sp.setAttribute("aria-hidden", "true");
      const offsetX = burst ? (Math.random() - 0.5) * 28 : (Math.random() - 0.5) * 10;
      const offsetY = burst ? (Math.random() - 0.5) * 28 : (Math.random() - 0.5) * 10;
      const size = burst ? 10 + Math.random() * 6 : 8 + Math.random() * 5;
      const isGold = Math.random() > 0.35;
      sp.textContent = isGold ? "✦" : "❄";
      sp.style.cssText = `
        position:fixed;
        left:${x + offsetX}px;
        top:${y + offsetY}px;
        font-size:${size}px;
        color:${isGold ? "#E8C868" : "#FAF8F3"};
        pointer-events:none;
        z-index:99998;
        animation:santaSparkleFade ${burst ? 650 : 520}ms ease-out forwards;
      `;
      document.body.appendChild(sp);
      setTimeout(() => sp.remove(), 700);
    }
  }

  window.addEventListener(
    "pointermove",
    (e) => {
      mouseX = e.clientX;
      mouseY = e.clientY;
      visible = true;

      const target = e.target;
      const onInput =
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT");
      santaEl.style.opacity = onInput ? "0.25" : "1";

      const now = performance.now();
      if (!onInput && now - lastSparkleAt > 48) {
        lastSparkleAt = now;
        spawnSparkle(mouseX + 10, mouseY + 14, false);
      }
    },
    { passive: true }
  );

  window.addEventListener(
    "pointerdown",
    (e) => {
      spawnSparkle(e.clientX, e.clientY, true);
    },
    { passive: true }
  );

  document.addEventListener("mouseleave", () => {
    visible = false;
    santaEl.style.opacity = "0";
  });

  function animate() {
    if (visible) {
      const dx = mouseX - curX;
      curX += dx * 0.35;
      curY += (mouseY - curY) * 0.35;
      const tilt = Math.max(-18, Math.min(18, dx * 0.7));
      santaEl.style.transform = `translate(${curX - 6}px, ${curY - 4}px) rotate(${tilt.toFixed(1)}deg)`;
    }
    requestAnimationFrame(animate);
  }
  animate();
})();
