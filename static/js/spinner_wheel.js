(function () {
  const root = document.getElementById("secret-santa-spinner-root");
  if (!root) return;

  const SLICE_COLORS = [
    { bg: "#9F1239", text: "#FFF5F7" },
    { bg: "#1E1B4B", text: "#F8FAFC" },
    { bg: "#701A75", text: "#FDF4FF" },
    { bg: "#F5C77E", text: "#120C24" },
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

  function ensureBlastStyles() {
    if (document.getElementById("kgs-blast-styles")) return;
    const style = document.createElement("style");
    style.id = "kgs-blast-styles";
    style.textContent = `
      @keyframes kgsBlastPopIn {
        0% { opacity: 0; transform: scale(0.45) translateY(20px); }
        65% { opacity: 1; transform: scale(1.05) translateY(-4px); }
        100% { opacity: 1; transform: scale(1) translateY(0); }
      }
      @keyframes kgsBlastRing {
        0% { opacity: 0.9; transform: scale(0.4); }
        100% { opacity: 0; transform: scale(2.1); }
      }
      @keyframes kgsPointerBounce {
        0%, 100% { transform: translateY(0); }
        50% { transform: translateY(-5px); }
      }
      @keyframes kgsWheelHalo {
        0%, 100% { box-shadow: 0 18px 45px rgba(5, 27, 16, 0.35), 0 0 22px rgba(212, 175, 55, 0.25); }
        50% { box-shadow: 0 18px 45px rgba(5, 27, 16, 0.35), 0 0 42px rgba(232, 200, 104, 0.55); }
      }
      @keyframes kgsSpinBtnGlow {
        0%, 100% { box-shadow: 0 10px 26px rgba(212, 175, 55, 0.35); transform: translateY(0); }
        50% { box-shadow: 0 14px 36px rgba(232, 200, 104, 0.6); transform: translateY(-2px); }
      }
      @keyframes kgsBulbBlink {
        0%, 100% { opacity: 0.35; }
        50% { opacity: 1; }
      }
      .kgs-wheel-pointer {
        animation: kgsPointerBounce 1.6s ease-in-out infinite;
      }
      .kgs-wheel-halo {
        animation: kgsWheelHalo 3s ease-in-out infinite;
      }
      .kgs-spin-btn-pulse {
        animation: kgsSpinBtnGlow 2.2s ease-in-out infinite;
      }
      .kgs-bulb-even { animation: kgsBulbBlink 1.3s ease-in-out infinite; }
      .kgs-bulb-odd { animation: kgsBulbBlink 1.3s ease-in-out 0.65s infinite; }
      @media (prefers-reduced-motion: reduce) {
        .kgs-wheel-pointer, .kgs-wheel-halo, .kgs-spin-btn-pulse, .kgs-bulb-even, .kgs-bulb-odd {
          animation: none !important;
        }
      }
      .kgs-blast-card {
        animation: kgsBlastPopIn 0.55s cubic-bezier(0.22, 1.28, 0.36, 1) forwards;
      }
      .kgs-blast-ring {
        width: 16rem;
        height: 16rem;
        border: 4px solid #E8C868;
        animation: kgsBlastRing 0.95s ease-out forwards;
      }
    `;
    document.head.appendChild(style);
  }

  function showRevealBlastPopup(recipient) {
    if (!recipient) return;
    ensureBlastStyles();
    document.getElementById("kgs-spin-blast-modal")?.remove();

    const batchVal = recipient.batch || recipient.department;
    const genderVal = recipient.gender;
    const detailsHtml =
      batchVal || genderVal
        ? `<div class="mt-4 flex flex-wrap items-center justify-center gap-2 text-xs font-semibold text-ivory/95">
            ${batchVal ? `<span class="rounded-full border border-gold-400/40 bg-forest-950/70 px-3 py-1">Batch: ${esc(batchVal)}</span>` : ""}
            ${genderVal ? `<span class="rounded-full border border-gold-400/40 bg-forest-950/70 px-3 py-1">Gender: ${esc(genderVal)}</span>` : ""}
          </div>`
        : "";

    const overlay = document.createElement("div");
    overlay.id = "kgs-spin-blast-modal";
    overlay.className =
      "fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm";
    overlay.style.backgroundColor = "rgba(18, 12, 36, 0.84)";
    overlay.innerHTML = `
      <canvas id="kgs-blast-canvas" class="pointer-events-none fixed inset-0 h-full w-full"></canvas>
      <div class="relative flex w-full max-w-md items-center justify-center">
        <div aria-hidden="true" class="kgs-blast-ring pointer-events-none absolute rounded-full"></div>
        <div class="kgs-blast-card relative w-full overflow-hidden rounded-2xl border-2 border-gold-400 bg-gradient-to-br from-forest-950 via-forest-900 to-forest-800 p-8 text-center text-white shadow-xl" style="box-shadow: 0 24px 60px rgba(0,0,0,0.6), 0 0 38px rgba(245,199,126,0.34);">
          <div class="inline-flex items-center gap-1.5 rounded-full border border-gold-400/40 bg-forest-950/70 px-3.5 py-1 text-[11px] font-bold uppercase tracking-[0.2em] text-gold-300">
            Secret Santa Revealed!
          </div>
          <div class="mt-5 text-xs uppercase tracking-[0.2em] text-ivory/75">You Are Secret Santa For</div>
          <div class="text-gold-shimmer mt-3 font-serif text-4xl font-bold tracking-tight sm:text-5xl">${esc(recipient.fullName)}</div>
          ${detailsHtml}
          <div class="mt-5 inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3.5 py-1 text-xs text-ivory/85">
            Keep it a joyful secret! (One spin per employee)
          </div>
          <div class="mt-7">
            <button type="button" id="btn-close-blast-popup" class="btn-gold w-full py-3 text-sm font-bold shadow-lg">
              Continue
            </button>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(overlay);

    const canvas = document.getElementById("kgs-blast-canvas");
    const ctx = canvas?.getContext("2d");
    let animId = null;

    if (canvas && ctx) {
      const resize = () => {
        canvas.width = window.innerWidth;
        canvas.height = window.innerHeight;
      };
      resize();

      const COLORS = ["#FDE68A", "#FB7185", "#E11D48", "#C084FC", "#FFF5F7", "#F59E0B"];
      const particles = [];
      const spawnBurst = (count, cx, cy, minSpeed, maxSpeed) => {
        for (let i = 0; i < count; i++) {
          const angle = Math.random() * Math.PI * 2;
          const speed = minSpeed + Math.random() * (maxSpeed - minSpeed);
          particles.push({
            x: cx,
            y: cy,
            vx: Math.cos(angle) * speed,
            vy: Math.sin(angle) * speed - 2.5,
            size: 5 + Math.random() * 7,
            color: COLORS[i % COLORS.length],
            rot: Math.random() * Math.PI * 2,
            vRot: (Math.random() - 0.5) * 0.25,
            alpha: 1,
            gravity: 0.18 + Math.random() * 0.08,
            drag: 0.985,
          });
        }
      };

      spawnBurst(140, canvas.width / 2, canvas.height / 2, 5, 18);
      setTimeout(() => {
        if (document.body.contains(overlay)) {
          spawnBurst(90, canvas.width / 2, canvas.height * 0.42, 4, 15);
        }
      }, 280);

      const tick = () => {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        for (let i = particles.length - 1; i >= 0; i--) {
          const p = particles[i];
          p.vx *= p.drag;
          p.vy = p.vy * p.drag + p.gravity;
          p.x += p.vx;
          p.y += p.vy;
          p.rot += p.vRot;
          p.alpha -= 0.008;
          if (p.alpha <= 0 || p.y > canvas.height + 40) {
            particles.splice(i, 1);
            continue;
          }
          ctx.save();
          ctx.globalAlpha = Math.max(0, p.alpha);
          ctx.translate(p.x, p.y);
          ctx.rotate(p.rot);
          ctx.fillStyle = p.color;
          ctx.fillRect(-p.size / 2, -p.size / 4, p.size, p.size / 2);
          ctx.restore();
        }
        if (particles.length > 0 && document.body.contains(overlay)) {
          animId = requestAnimationFrame(tick);
        }
      };
      animId = requestAnimationFrame(tick);
    }

    const closePopup = () => {
      if (animId) cancelAnimationFrame(animId);
      document.removeEventListener("keydown", onEsc);
      overlay.remove();
    };
    const onEsc = (e) => {
      if (e.key === "Escape") closePopup();
    };
    document.addEventListener("keydown", onEsc);
    document.getElementById("btn-close-blast-popup")?.addEventListener("click", closePopup);
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) closePopup();
    });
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
    ensureBlastStyles();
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
      root.innerHTML = `
        <div class="mx-auto max-w-lg">
          <div class="relative overflow-hidden rounded-2xl border-2 border-gold-400 bg-gradient-to-br from-forest-950 via-forest-900 to-forest-800 p-6 text-center text-white shadow-lg">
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

    const rimBulbsSvg = Array.from({ length: 16 }, (_, i) => {
      const ang = ((i * 360) / 16 - 90) * (Math.PI / 180);
      const bx = 180 + Math.cos(ang) * 172;
      const by = 180 + Math.sin(ang) * 172;
      const fill = i % 3 === 0 ? "#FDE68A" : i % 3 === 1 ? "#FB7185" : "#FFF5F7";
      const cls = i % 2 === 0 ? "kgs-bulb-even" : "kgs-bulb-odd";
      return `<circle cx="${bx.toFixed(1)}" cy="${by.toFixed(1)}" r="3.4" fill="${fill}" class="${cls}" />`;
    }).join("");

    let overlayHtml = "";
    if (!state.spinner?.unlocked) {
      if (state.spinner?.reason === "COUNTDOWN" && state.spinner?.unlockAt) {
        const cd = calcCountdown(state.spinner.unlockAt);
        overlayHtml = `
          <div class="absolute inset-0 z-10 flex flex-col items-center justify-center rounded-full bg-forest-950/85 p-3 text-center text-white backdrop-blur-sm">
            <div class="text-xs font-bold uppercase tracking-[0.18em] text-gold-300">Spinner Unlocks In</div>
            <div class="mt-3 grid grid-cols-4 gap-1.5" id="spinner-cd-grid">
              <div class="rounded-lg border border-gold-400/40 bg-forest-900/90 px-2 py-1.5"><div id="scd-d" class="font-mono text-base font-bold">${String(cd.days).padStart(2, "0")}</div><div class="text-[10px] text-gold-300">D</div></div>
              <div class="rounded-lg border border-gold-400/40 bg-forest-900/90 px-2 py-1.5"><div id="scd-h" class="font-mono text-base font-bold">${String(cd.hours).padStart(2, "0")}</div><div class="text-[10px] text-gold-300">H</div></div>
              <div class="rounded-lg border border-gold-400/40 bg-forest-900/90 px-2 py-1.5"><div id="scd-m" class="font-mono text-base font-bold">${String(cd.minutes).padStart(2, "0")}</div><div class="text-[10px] text-gold-300">M</div></div>
              <div class="rounded-lg border border-gold-400/40 bg-forest-900/90 px-2 py-1.5"><div id="scd-s" class="font-mono text-base font-bold">${String(cd.seconds).padStart(2, "0")}</div><div class="text-[10px] text-gold-300">S</div></div>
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
        ? `<button type="button" id="btn-spin-now" class="btn-gold kgs-spin-btn-pulse px-8 py-3.5 text-base transition hover:scale-105">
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
          <div aria-hidden="true" class="kgs-wheel-pointer relative z-20 -mb-4 flex h-10 w-10 items-center justify-center">
            <div class="h-0 w-0 border-x-[14px] border-t-[24px] border-x-transparent border-t-crimson-600 drop-shadow-[0_3px_4px_rgba(0,0,0,0.45)]"></div>
          </div>
          <div class="relative" style="width: clamp(235px, 74vw, 384px); height: clamp(235px, 74vw, 384px);">
            <div id="wheel-disc" class="kgs-wheel-halo h-full w-full rounded-full border-4 border-gold-400" style="transform: rotate(${rotation}deg);">
              <svg viewBox="0 0 360 360" class="h-full w-full rounded-full">
                ${wedgesSvg}
                ${rimBulbsSvg}
                <circle cx="180" cy="180" r="28" fill="#120C24" stroke="#F5C77E" stroke-width="4" />
                <text x="180" y="184" fill="#FDE68A" font-size="11" font-weight="800" text-anchor="middle">KGS</text>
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
            showRevealBlastPopup(data.recipient);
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
