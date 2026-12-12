document.querySelectorAll("[data-countdown-target]").forEach((root) => {
  const targetIso = root.getAttribute("data-countdown-target");
  if (!targetIso) return;

  const daysEl = root.querySelector('[data-unit="days"]');
  const hoursEl = root.querySelector('[data-unit="hours"]');
  const minsEl = root.querySelector('[data-unit="mins"]');
  const secsEl = root.querySelector('[data-unit="secs"]');
  const gridEl = root.querySelector("[data-countdown-grid]");
  const pastEl = root.querySelector("[data-countdown-past]");

  const tick = () => {
    const diff = new Date(targetIso).getTime() - Date.now();
    if (diff <= 0) {
      if (gridEl) gridEl.classList.add("hidden");
      if (pastEl) pastEl.classList.remove("hidden");
      return false;
    }
    const d = Math.floor(diff / (1000 * 60 * 60 * 24));
    const h = Math.floor((diff / (1000 * 60 * 60)) % 24);
    const m = Math.floor((diff / (1000 * 60)) % 60);
    const s = Math.floor((diff / 1000) % 60);
    if (daysEl) daysEl.textContent = String(d).padStart(2, "0");
    if (hoursEl) hoursEl.textContent = String(h).padStart(2, "0");
    if (minsEl) minsEl.textContent = String(m).padStart(2, "0");
    if (secsEl) secsEl.textContent = String(s).padStart(2, "0");
    return true;
  };

  if (tick()) {
    const id = setInterval(() => {
      if (!tick()) clearInterval(id);
    }, 1000);
  }
});
