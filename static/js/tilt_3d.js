document.querySelectorAll(".tilt-3d-card").forEach((card) => {
  const maxTilt = Number(card.getAttribute("data-max-tilt") || "6");
  const glowColor =
    card.getAttribute("data-glow") || "rgba(232, 200, 104, 0.22)";
  const glare = card.querySelector(".tilt-3d-glare");

  card.addEventListener("mousemove", (e) => {
    const rect = card.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width;
    const py = (e.clientY - rect.top) / rect.height;
    const rotateY = (px - 0.5) * maxTilt * 2;
    const rotateX = (0.5 - py) * maxTilt * 2;
    card.style.transform = `perspective(1000px) rotateX(${rotateX.toFixed(2)}deg) rotateY(${rotateY.toFixed(2)}deg) scale3d(1.02, 1.02, 1.02)`;
    card.style.transition = "transform 120ms ease-out";
    if (glare) {
      glare.style.opacity = "1";
      glare.style.background = `radial-gradient(circle at ${px * 100}% ${py * 100}%, ${glowColor}, transparent 60%)`;
    }
  });

  card.addEventListener("mouseleave", () => {
    card.style.transform =
      "perspective(1000px) rotateX(0deg) rotateY(0deg) scale3d(1, 1, 1)";
    card.style.transition = "transform 450ms cubic-bezier(0.22, 1, 0.36, 1)";
    if (glare) glare.style.opacity = "0";
  });
});
