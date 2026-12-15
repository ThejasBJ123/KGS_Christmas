(function () {
  const root = document.getElementById("secret-santa-spinner-root");
  if (!root) return;

  const SLICE_COLORS = [
    { bg: "#0B3B24", text: "#FAF8F3" },
    { bg: "#A62639", text: "#FAF8F3" },
    { bg: "#C9A227", text: "#051B10" },
    { bg: "#19633F", text: "#FAF8F3" },
  ];

  let state = JSON.parse(root.getAttribute("data-initial-state") || "{}");
  let rotation = 0;
  let spinning = false;
  let countdownTimer = null;

  function esc(val) {
    return String(val ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function polarToCartesian(cx, cy, r, angleDegFromTop) {
    const rad = ((angleDegFromTop - 90) * Math.PI) / 180;
    return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
  }

  function describeWedge(cx, cy, r, startDeg, endDeg) {
    const start = polarToCartesian(cx, cy, r, endDeg);
    const end = polarToCartesian(cx, cy, r, startDeg);
    const largeArc = endDeg - startDeg <= 180 ? "0" : "1";
    return `M ${cx} ${cy} L ${start.x} ${start.y} A ${r} ${r} 0 ${largeArc} 0 ${end.x} ${end.y} Z`;
  }

  function truncateLabel(name, maxLen) {
    return name.length > maxLen ? name.slice(0, maxLen - 1) + "…" : name;
  }

  function calcCountdown(iso) {
    const diff = new Date(iso).getTime() - Date.now();
    if (diff <= 0) return { days: 0, hours: 0, minutes: 0, seconds: 0, done: true };
    return {
      days: Math.floor(diff / (1000 * 60 * 60 * 24)),
      hours: Math.floor((diff / (1000 * 60 * 60)) % 24),
      minutes: Math.floor((diff / (1000 * 60)) % 60),
      seconds: Math.floor((diff / 1000) % 60),
      done: false,
    };
  }

  async function refreshState() {
    try {
      const res = await window.kgsApiFetch("/api/employee/secret-santa", {
        cache: "no-store",
      });
      if (res.ok) {
        state = await res.json();
        render();
      }
    } catch {
      // ignore transient poll errors
    }
  }

  function render() {
    if (countdownTimer) {
      clearInterval(countdownTimer);
      countdownTimer = null;
    }

    if (state.hasSpun && state.recipient) {
      const batchVal = state.recipient.batch || state.recipient.department;
      const genderVal = state.recipient.gender;
      const detailsHtml =
        batchVal || genderVal
          ? `<div class="mt-3 flex flex-wrap items-center justify-center gap-2 text-xs font-semibold text-ivory/95">
              ${batchVal ? `<span class="rounded-full border border-gold-400/40 bg-forest-950/70 px-3 py-1">Batch: ${esc(batchVal)}</span>` : ""}
              ${genderVal ? `<span class="rounded-full border border-gold-400/40 bg-forest-950/70 px-3 py-1">Gender: ${esc(genderVal)}</span>` : ""}
            </div>`
          : "";
      const notesHtml = state.recipient.notes
        ? `<div class="rounded-xl border border-gold-400/40 bg-gold-100/50 p-4">
            <div class="text-xs font-bold uppercase tracking-wider text-crimson-700">Helpful Notes / Restrictions</div>
            <p class="mt-1 text-sm text-forest-950">${esc(state.recipient.notes)}</p>
          </div>`
        : "";

      root.innerHTML = `
        <div class="grid gap-6 md:grid-cols-12 md:items-center">
          <div class="relative overflow-hidden rounded-2xl border-2 border-gold-400 bg-gradient-to-br from-forest-950 via-forest-900 to-forest-800 p-6 text-center text-white shadow-lg md:col-span-6">
            <div class="inline-flex items-center gap-1.5 rounded-full border border-gold-400/40 bg-forest-950/70 px-3 py-1 text-[11px] font-bold uppercase tracking-[0.2em] text-gold-300">
              Your Spin Result (Locked)
            </div>
            <div class="mt-4 text-xs uppercase tracking-widest text-ivory/75">You Are Secret Santa For</div>
            <div class="mt-2 font-serif text-3xl font-bold text-gold-300">${esc(state.recipient.fullName)}</div>
            ${detailsHtml}
            <div class="mt-4 inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs text-ivory/80">
              Keep it a joyful secret! (One spin per employee)
            </div>
          </div>
          <div class="space-y-4 md:col-span-6">
            <div class="rounded-xl border border-forest-900/10 bg-forest-50 p-4">
              <div class="text-xs font-bold uppercase tracking-wider text-forest-800">Their Wishlist & Gift Preferences</div>
              <p class="mt-2 text-sm text-forest-950">${esc(state.recipient.giftPreferences || "No specific wishlist added yet — feel free to surprise them thoughtfully!")}</p>
            </div>
            ${notesHtml}
          </div>
        </div>`;
      return;
    }

    const wheelNames =
      state.wheelNames && state.wheelNames.length > 0
        ? state.wheelNames
        : ["Colleague 1", "Colleague 2", "Colleague 3", "Colleague 4"];
    const count = wheelNames.length;
    const sliceDeg = 360 / count;
    const labelFontSize = count > 14 ? 8.5 : count > 10 ? 10 : 11.5;

    const wedgesSvg =
      count === 1
        ? `<g>
            <circle cx="180" cy="180" r="178" fill="${SLICE_COLORS[0].bg}" stroke="#E8C868" stroke-width="2" />
            <text x="180" y="96" fill="${SLICE_COLORS[0].text}" font-size="14" font-weight="700" text-anchor="middle">${esc(truncateLabel(wheelNames[0], 18))}</text>
          </g>`
        : wheelNames
            .map((name, idx) => {
              const startDeg = idx * sliceDeg;
              const endDeg = (idx + 1) * sliceDeg;
              const midDeg = startDeg + sliceDeg / 2;
              const palette = SLICE_COLORS[idx % SLICE_COLORS.length];
              return `
          <g>
            <path d="${describeWedge(180, 180, 178, startDeg, endDeg)}" fill="${palette.bg}" stroke="#E8C868" stroke-width="1.5" />
            <g transform="translate(180, 180) rotate(${midDeg - 90})">
              <text x="112" y="4" fill="${palette.text}" font-size="${labelFontSize}" font-weight="700" text-anchor="middle">${esc(truncateLabel(name, count > 12 ? 12 : 15))}</text>
            </g>
          </g>`;
            })
            .join("");

    let overlayHtml = "";
    if (!state.spinner?.unlocked) {
      if (state.spinner?.reason === "COUNTDOWN" && state.spinner?.unlockAt) {
        const cd = calcCountdown(state.spinner.unlockAt);
        overlayHtml = `
          <div class="absolute inset-0 z-10 flex flex-col items-center justify-center rounded-full bg-forest-950/85 p-6 text-center text-white backdrop-blur-sm">
            <div class="text-xs font-bold uppercase tracking-[0.2em] text-gold-300">Spinner Unlocks In</div>
            <div class="mt-3 grid grid-cols-4 gap-2" id="spinner-cd-grid">
              <div class="rounded-lg border border-gold-400/40 bg-forest-900/90 px-2.5 py-1.5"><div id="scd-d" class="font-mono text-lg font-bold">${String(cd.days).padStart(2, "0")}</div><div class="text-[10px] text-gold-300">D</div></div>
              <div class="rounded-lg border border-gold-400/40 bg-forest-900/90 px-2.5 py-1.5"><div id="scd-h" class="font-mono text-lg font-bold">${String(cd.hours).padStart(2, "0")}</div><div class="text-[10px] text-gold-300">H</div></div>
              <div class="rounded-lg border border-gold-400/40 bg-forest-900/90 px-2.5 py-1.5"><div id="scd-m" class="font-mono text-lg font-bold">${String(cd.minutes).padStart(2, "0")}</div><div class="text-[10px] text-gold-300">M</div></div>
              <div class="rounded-lg border border-gold-400/40 bg-forest-900/90 px-2.5 py-1.5"><div id="scd-s" class="font-mono text-lg font-bold">${String(cd.seconds).padStart(2, "0")}</div><div class="text-[10px] text-gold-300">S</div></div>
            </div>
          </div>`;
      } else {
        overlayHtml = `
          <div class="absolute inset-0 z-10 flex flex-col items-center justify-center rounded-full bg-forest-950/85 p-6 text-center text-white backdrop-blur-sm">
            <div class="font-serif text-lg font-bold">Spinner Waiting</div>
            <p class="mt-1 max-w-[220px] text-xs text-ivory/80">${esc(state.spinner?.message || "")}</p>
          </div>`;
      }
    }

    const controlsHtml =
      state.spinner?.unlocked && state.assigned
        ? `<button type="button" id="btn-spin-now" class="btn-gold px-8 py-3.5 text-base shadow-[0_10px_28px_rgba(212,175,55,0.35)] transition hover:scale-105">
            SPIN THE WHEEL
          </button>
          <p class="max-w-md text-xs text-forest-900/70">
            Your own name is excluded from the wheel. Spin once to reveal the Secret Santa partner assigned for you!
          </p>`
        : `<p class="max-w-md text-sm text-forest-900/75">${esc(state.spinner?.message || "")}</p>
           <button type="button" id="btn-refresh-spin" class="btn-secondary px-4 py-2 text-xs">Check Activation Status</button>`;

    root.innerHTML = `
      <div class="flex flex-col items-center py-4">
        <div id="spinner-err" class="mb-4 hidden w-full max-w-md rounded-xl border border-crimson-600/30 bg-crimson-100 px-4 py-3 text-center text-sm font-medium text-crimson-700"></div>
        <div class="relative flex flex-col items-center">
          <div aria-hidden="true" class="relative z-20 -mb-4 flex h-10 w-10 items-center justify-center">
            <div class="h-0 w-0 border-x-[14px] border-t-[24px] border-x-transparent border-t-crimson-600 drop-shadow-[0_3px_4px_rgba(0,0,0,0.45)]"></div>
          </div>
          <div class="relative h-80 w-80 sm:h-96 sm:w-96">
            <div id="wheel-disc" class="h-full w-full rounded-full border-4 border-gold-400 shadow-[0_18px_45px_rgba(5,27,16,0.35)]" style="transform: rotate(${rotation}deg);">
              <svg viewBox="0 0 360 360" class="h-full w-full rounded-full">
                ${wedgesSvg}
                <circle cx="180" cy="180" r="28" fill="#051B10" stroke="#E8C868" stroke-width="4" />
                <text x="180" y="184" fill="#E8C868" font-size="11" font-weight="800" text-anchor="middle">KGS</text>
              </svg>
            </div>
            ${overlayHtml}
          </div>
        </div>
        <div class="mt-6 flex flex-col items-center gap-3 text-center">${controlsHtml}</div>
      </div>`;

    const refreshBtn = document.getElementById("btn-refresh-spin");
    if (refreshBtn) refreshBtn.addEventListener("click", refreshState);

    const spinBtn = document.getElementById("btn-spin-now");
    if (spinBtn) {
      spinBtn.addEventListener("click", async () => {
        if (spinning) return;
        spinning = true;
        spinBtn.disabled = true;
        spinBtn.textContent = "Spinning the Wheel...";
        const errBox = document.getElementById("spinner-err");
        if (errBox) errBox.classList.add("hidden");

        try {
          const res = await window.kgsApiFetch("/api/employee/secret-santa", {
            method: "POST",
          });
          const data = await res.json();
          if (!res.ok) {
            if (errBox) {
              errBox.textContent = data.error || "Unable to spin right now.";
              errBox.classList.remove("hidden");
            }
            spinning = false;
            spinBtn.disabled = false;
            spinBtn.textContent = "SPIN THE WHEEL";
            await refreshState();
            return;
          }

          const targetName = data.targetName;
          let targetIndex = wheelNames.findIndex((n) => n === targetName);
          if (targetIndex === -1) targetIndex = 0;

          const centerDeg = (targetIndex + 0.5) * sliceDeg;
          const jitter = (Math.random() - 0.5) * (sliceDeg * 0.35);
          const targetAngleMod = ((360 - centerDeg + jitter) % 360 + 360) % 360;
          const currentMod = ((rotation % 360) + 360) % 360;
          const deltaMod = (targetAngleMod - currentMod + 360) % 360;
          rotation = rotation + 360 * 7 + deltaMod;

          const disc = document.getElementById("wheel-disc");
          if (disc) {
            disc.style.transition = "transform 4.8s cubic-bezier(0.12, 0.88, 0.16, 1)";
            disc.style.transform = `rotate(${rotation}deg)`;
          }

          setTimeout(() => {
            spinning = false;
            state.hasSpun = true;
            state.revealedAt = data.revealedAt;
            state.recipient = data.recipient;
            render();
          }, 4800);
        } catch {
          spinning = false;
          spinBtn.disabled = false;
          spinBtn.textContent = "SPIN THE WHEEL";
        }
      });
    }

    if (
      !state.spinner?.unlocked &&
      state.spinner?.reason === "COUNTDOWN" &&
      state.spinner?.unlockAt
    ) {
      countdownTimer = setInterval(() => {
        const next = calcCountdown(state.spinner.unlockAt);
        const dEl = document.getElementById("scd-d");
        const hEl = document.getElementById("scd-h");
        const mEl = document.getElementById("scd-m");
        const sEl = document.getElementById("scd-s");
        if (dEl) dEl.textContent = String(next.days).padStart(2, "0");
        if (hEl) hEl.textContent = String(next.hours).padStart(2, "0");
        if (mEl) mEl.textContent = String(next.minutes).padStart(2, "0");
        if (sEl) sEl.textContent = String(next.seconds).padStart(2, "0");
        if (next.done) {
          clearInterval(countdownTimer);
          refreshState();
        }
      }, 1000);
    }
  }

  render();
})();
