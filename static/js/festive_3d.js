import * as THREE from "/static/vendor/three.module.min.js";

const container = document.getElementById("festive-3d-canvas");
if (container) {
  const prefersReducedMotion =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: true,
      powerPreference: "high-performance",
    });
  } catch {
    renderer = null;
  }

  if (renderer) {
    const width = container.clientWidth || window.innerWidth;
    const height = container.clientHeight || 660;

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.18;
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    scene.fog = new THREE.FogExp2(0x1b0e2a, 0.025);

    const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 100);
    camera.position.set(0, 1.8, 12.4);

    // Soft circular radial texture for realistic 3D bokeh snow & golden light orbs
    function createSoftParticleTexture(innerColor, midColor) {
      const c = document.createElement("canvas");
      c.width = 64;
      c.height = 64;
      const ctx = c.getContext("2d");
      const grad = ctx.createRadialGradient(32, 32, 2, 32, 32, 30);
      grad.addColorStop(0, innerColor);
      grad.addColorStop(0.45, midColor);
      grad.addColorStop(1, "rgba(255,255,255,0)");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, 64, 64);
      const tex = new THREE.CanvasTexture(c);
      return tex;
    }

    // Lighting matching Arctic Aurora sky & warm village windows
    const ambientLight = new THREE.AmbientLight(0xdbeafe, 0.92);
    scene.add(ambientLight);

    const moonLight = new THREE.DirectionalLight(0xfde68a, 0.95);
    moonLight.position.set(-4, 9, 6);
    scene.add(moonLight);

    const warmKeyLight = new THREE.PointLight(0xfde68a, 24, 28, 1.4);
    warmKeyLight.position.set(2.5, 4.5, 6.5);
    scene.add(warmKeyLight);

    const auroraRimLight = new THREE.PointLight(0xfb7185, 16, 26, 1.5);
    auroraRimLight.position.set(-5.5, 3.5, -2.5);
    scene.add(auroraRimLight);

    const leftWindowGlow = new THREE.PointLight(0xff9f38, 10, 10, 1.5);
    leftWindowGlow.position.set(-2.5, -0.9, 1.4);
    scene.add(leftWindowGlow);

    const rightWindowGlow = new THREE.PointLight(0xff9f38, 11, 11, 1.5);
    rightWindowGlow.position.set(2.6, -0.7, 1.5);
    scene.add(rightWindowGlow);

    const villageGroup = new THREE.Group();
    const updateLayout = (w, h) => {
      const safeH = h || 620;
      const aspect = w / safeH;
      const halfFovRad = THREE.MathUtils.degToRad(21);
      const visibleHalfW = Math.tan(halfFovRad) * camera.position.z * aspect;
      const fitScale = (visibleHalfW * 0.94) / 5.5;
      const maxScale = w < 640 ? 0.68 : w < 1024 ? 0.78 : 0.86;
      const finalScale = Math.max(0.38, Math.min(maxScale, fitScale));
      villageGroup.scale.setScalar(finalScale);
      villageGroup.position.y = w < 640 ? -1.48 : w < 1024 ? -1.3 : -1.18;
    };
    updateLayout(width, height);
    scene.add(villageGroup);

    // Shared Materials (Royal Velvet, Crimson & Champagne — Minimal Green)
    const snowMat = new THREE.MeshStandardMaterial({
      color: 0xfff7fa,
      roughness: 0.82,
      metalness: 0.05,
    });
    const pineDarkMat = new THREE.MeshStandardMaterial({
      color: 0x2e294e,
      roughness: 0.58,
      metalness: 0.14,
    });
    const pineMidMat = new THREE.MeshStandardMaterial({
      color: 0x473d70,
      roughness: 0.55,
      metalness: 0.16,
    });
    const pineCreamMat = new THREE.MeshStandardMaterial({
      color: 0xf5d0a9,
      roughness: 0.5,
      metalness: 0.18,
    });
    const wallCreamMat = new THREE.MeshStandardMaterial({
      color: 0xfff1f2,
      roughness: 0.68,
    });
    const wallGingerMat = new THREE.MeshStandardMaterial({
      color: 0xc084fc,
      roughness: 0.68,
    });
    const roofCrimsonMat = new THREE.MeshStandardMaterial({
      color: 0xbe123c,
      roughness: 0.42,
      metalness: 0.16,
    });
    const goldMat = new THREE.MeshStandardMaterial({
      color: 0xfde68a,
      emissive: 0x92400e,
      emissiveIntensity: 0.55,
      roughness: 0.18,
      metalness: 0.85,
    });
    const crimsonOrbMat = new THREE.MeshStandardMaterial({
      color: 0xf43f5e,
      emissive: 0x4c0519,
      emissiveIntensity: 0.35,
      roughness: 0.2,
      metalness: 0.65,
    });
    const windowGlowMat = new THREE.MeshStandardMaterial({
      color: 0xffe4a0,
      emissive: 0xffa733,
      emissiveIntensity: 1.8,
      roughness: 0.2,
    });
    const woodMat = new THREE.MeshStandardMaterial({
      color: 0x5c3822,
      roughness: 0.85,
    });

    // Snowy Ground Horizon Floor
    const ground = new THREE.Mesh(
      new THREE.CylinderGeometry(14, 14, 1.2, 48),
      snowMat
    );
    ground.scale.set(1.35, 1, 0.45);
    ground.position.set(0, -2.7, -0.4);
    villageGroup.add(ground);

    // Front snow drifts for sculptural depth
    const driftSpecs = [
      { x: -4.8, y: -2.18, z: 1.4, sx: 2.2, sy: 0.35, sz: 1.1 },
      { x: -1.3, y: -2.18, z: 1.65, sx: 2.0, sy: 0.3, sz: 1.0 },
      { x: 1.5, y: -2.18, z: 1.6, sx: 2.1, sy: 0.32, sz: 1.05 },
      { x: 5.0, y: -2.16, z: 1.3, sx: 2.3, sy: 0.38, sz: 1.1 },
    ];
    driftSpecs.forEach((d) => {
      const drift = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 16), snowMat);
      drift.scale.set(d.sx, d.sy, d.sz);
      drift.position.set(d.x, d.y, d.z);
      villageGroup.add(drift);
    });

    // Helper: Layered frosted 3D Christmas Pine Tree
    function createSnowTree(x, z, scale, mat, withOrnaments) {
      const tree = new THREE.Group();
      const trunk = new THREE.Mesh(
        new THREE.CylinderGeometry(0.14, 0.18, 0.5, 12),
        woodMat
      );
      trunk.position.y = 0.22;
      tree.add(trunk);

      const tiers = [
        { r: 0.92, h: 1.05, y: 0.85 },
        { r: 0.74, h: 0.92, y: 1.45 },
        { r: 0.56, h: 0.8, y: 1.98 },
        { r: 0.38, h: 0.68, y: 2.45 },
      ];
      tiers.forEach((t, idx) => {
        const cone = new THREE.Mesh(new THREE.ConeGeometry(t.r, t.h, 18), mat);
        cone.position.y = t.y;
        tree.add(cone);

        // Snow cap collar on top tiers
        if (idx >= 1) {
          const cap = new THREE.Mesh(
            new THREE.ConeGeometry(t.r * 0.56, t.h * 0.42, 16),
            snowMat
          );
          cap.position.y = t.y + t.h * 0.31;
          tree.add(cap);
        }
      });

      if (withOrnaments) {
        for (let i = 0; i < 6; i++) {
          const ang = i * 1.15;
          const orb = new THREE.Mesh(
            new THREE.SphereGeometry(0.085, 14, 14),
            i % 2 === 0 ? crimsonOrbMat : goldMat
          );
          const rad = 0.72 - i * 0.08;
          orb.position.set(
            Math.cos(ang) * rad,
            0.72 + i * 0.28,
            Math.sin(ang) * rad
          );
          tree.add(orb);
        }
      }

      tree.position.set(x, -2.15, z);
      tree.scale.setScalar(scale);
      villageGroup.add(tree);
      return tree;
    }

    // Helper: Glowing Cozy Winter Cottage
    function createCottage(opts) {
      const house = new THREE.Group();
      const { x, z, w, h, d, wallMat, roofMat, twoStory } = opts;

      const body = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), wallMat);
      body.position.y = h / 2;
      house.add(body);

      // Pitched Roof (extruded triangular prism or rotated 4-sided cone)
      const roofH = twoStory ? 0.78 : 1.05;
      const roofGeo = new THREE.ConeGeometry(Math.max(w, d) * 0.78, roofH, 4);
      const roof = new THREE.Mesh(roofGeo, roofMat);
      roof.rotation.y = Math.PI / 4;
      roof.scale.set(w / Math.max(w, d), 1, d / Math.max(w, d));
      roof.position.y = h + roofH / 2 - 0.04;
      house.add(roof);

      // Thick Snow Cap on Roof
      const snowCap = new THREE.Mesh(
        new THREE.ConeGeometry(Math.max(w, d) * 0.8, roofH * 0.92, 4),
        snowMat
      );
      snowCap.rotation.y = Math.PI / 4;
      snowCap.scale.set(
        (w / Math.max(w, d)) * 1.03,
        1,
        (d / Math.max(w, d)) * 1.03
      );
      snowCap.position.y = h + roofH / 2 + 0.05;
      house.add(snowCap);

      // Chimney with snow puff
      const chimney = new THREE.Mesh(
        new THREE.BoxGeometry(0.24, 0.55, 0.24),
        roofMat
      );
      chimney.position.set(w * 0.24, h + roofH * 0.65, -d * 0.12);
      const chimCap = new THREE.Mesh(
        new THREE.SphereGeometry(0.16, 12, 12),
        snowMat
      );
      chimCap.scale.set(1.1, 0.65, 1.1);
      chimCap.position.set(w * 0.24, h + roofH * 0.65 + 0.28, -d * 0.12);
      house.add(chimney, chimCap);

      // Glowing Doorway
      const door = new THREE.Mesh(
        new THREE.BoxGeometry(0.32, 0.52, 0.06),
        windowGlowMat
      );
      door.position.set(0, 0.28, d / 2 + 0.01);
      house.add(door);

      // Glowing Windows Grid
      const winPositions = twoStory
        ? [
            [-0.48, 0.42],
            [0.48, 0.42],
            [-0.48, 0.96],
            [0.0, 0.96],
            [0.48, 0.96],
          ]
        : [
            [-0.42, 0.42],
            [0.42, 0.42],
            [-0.25, 0.92],
            [0.25, 0.92],
          ];
      winPositions.forEach(([wx, wy]) => {
        const win = new THREE.Mesh(
          new THREE.BoxGeometry(0.24, 0.28, 0.05),
          windowGlowMat
        );
        win.position.set(wx, wy, d / 2 + 0.015);
        house.add(win);
      });

      // Snowy front awning over doorway
      const awning = new THREE.Mesh(
        new THREE.BoxGeometry(0.68, 0.08, 0.24),
        snowMat
      );
      awning.position.set(0, 0.6, d / 2 + 0.11);
      house.add(awning);

      house.position.set(x, -2.15, z);
      villageGroup.add(house);
      return house;
    }

    // Build Village Skyline matching the reference image
    createSnowTree(-5.25, -0.3, 1.48, pineDarkMat, true);
    createSnowTree(-4.05, -0.95, 1.25, pineMidMat, false);
    createCottage({
      x: -2.45,
      z: 0.2,
      w: 1.45,
      h: 1.32,
      d: 1.25,
      wallMat: wallCreamMat,
      roofMat: roofCrimsonMat,
      twoStory: false,
    });
    createSnowTree(-0.9, -0.45, 1.08, pineMidMat, false);
    createSnowTree(0.25, -1.1, 1.15, pineCreamMat, false);
    createSnowTree(1.05, -0.65, 0.92, pineDarkMat, false);
    createCottage({
      x: 2.65,
      z: 0.12,
      w: 1.78,
      h: 1.45,
      d: 1.28,
      wallMat: wallGingerMat,
      roofMat: roofCrimsonMat,
      twoStory: true,
    });
    createSnowTree(4.15, 0.2, 0.72, pineMidMat, false);
    createSnowTree(5.05, -0.45, 1.42, pineDarkMat, true);

    // Glossy Baubles & Ornaments resting along the snow bank
    const groundOrbs = [
      { x: -5.85, z: 0.85, r: 0.24, mat: goldMat },
      { x: -3.55, z: 1.05, r: 0.26, mat: goldMat },
      { x: -3.1, z: 1.2, r: 0.15, mat: crimsonOrbMat },
      { x: -1.4, z: 1.1, r: 0.22, mat: goldMat },
      { x: 0.3, z: 1.15, r: 0.28, mat: crimsonOrbMat },
      { x: 0.85, z: 1.1, r: 0.2, mat: goldMat },
      { x: 3.7, z: 1.08, r: 0.25, mat: crimsonOrbMat },
      { x: 5.65, z: 0.85, r: 0.28, mat: goldMat },
    ];
    groundOrbs.forEach((o) => {
      const orb = new THREE.Mesh(
        new THREE.SphereGeometry(o.r, 20, 20),
        o.mat
      );
      orb.position.set(o.x, -2.16 + o.r * 0.75, o.z);
      villageGroup.add(orb);
    });

    // Floating 3D Snowflakes & Sky Star Ornaments (clear to the right of centered hero text)
    const skyStars = [];
    const starSpecs = [
      { pos: new THREE.Vector3(5.35, 2.35, 0.4), scale: 0.34, mat: goldMat, phase: 0 },
      { pos: new THREE.Vector3(5.85, 1.55, 0.8), scale: 0.22, mat: crimsonOrbMat, phase: 1.8 },
    ];
    starSpecs.forEach((sp) => {
      const g = new THREE.Group();
      for (let a = 0; a < 3; a++) {
        const bar = new THREE.Mesh(
          new THREE.BoxGeometry(sp.scale * 2.1, sp.scale * 0.26, sp.scale * 0.26),
          sp.mat
        );
        bar.rotation.z = (a * Math.PI) / 3;
        g.add(bar);
      }
      g.position.copy(sp.pos);
      villageGroup.add(g);
      skyStars.push({ group: g, baseY: sp.pos.y, phase: sp.phase });
    });

    // Multi-Layer 3D Animated Snowfall + Golden Bokeh Particles
    const crispSnowTex = createSoftParticleTexture(
      "rgba(255,255,255,1)",
      "rgba(240,248,255,0.65)"
    );
    const goldBokehTex = createSoftParticleTexture(
      "rgba(253,230,138,0.95)",
      "rgba(251,113,133,0.38)"
    );

    function createSnowLayer(count, size, opacity, spreadX, spreadY, minZ, maxZ, speedScale, tex) {
      const positions = new Float32Array(count * 3);
      const speeds = new Float32Array(count);
      const phases = new Float32Array(count);
      for (let i = 0; i < count; i++) {
        positions[i * 3] = (Math.random() - 0.5) * spreadX;
        positions[i * 3 + 1] = (Math.random() - 0.5) * spreadY;
        positions[i * 3 + 2] = minZ + Math.random() * (maxZ - minZ);
        speeds[i] = (0.45 + Math.random() * 0.85) * speedScale;
        phases[i] = Math.random() * Math.PI * 2;
      }
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
      const pts = new THREE.Points(
        geo,
        new THREE.PointsMaterial({
          map: tex,
          size,
          transparent: true,
          opacity,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
        })
      );
      scene.add(pts);
      return { geo, pts, count, speeds, phases, spreadX, spreadY };
    }

    const snowMid = createSnowLayer(340, 0.16, 0.82, 24, 14, -4, 4, 1.0, crispSnowTex);
    const snowFore = createSnowLayer(120, 0.3, 0.55, 22, 13, 3.2, 7.2, 1.35, crispSnowTex);
    const goldBokeh = createSnowLayer(75, 0.26, 0.72, 22, 11, -3, 3.5, 0.35, goldBokehTex);

    let targetPointerX = 0;
    let targetPointerY = 0;
    let smoothPointerX = 0;
    let smoothPointerY = 0;
    window.addEventListener(
      "pointermove",
      (e) => {
        targetPointerX = (e.clientX / window.innerWidth) * 2 - 1;
        targetPointerY = (e.clientY / window.innerHeight) * 2 - 1;
      },
      { passive: true }
    );

    const resizeObserver = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (!entry) return;
      const w = entry.contentRect.width;
      const h = entry.contentRect.height;
      if (w <= 0 || h <= 0) return;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
      updateLayout(w, h);
    });
    resizeObserver.observe(container);

    const updateLayer = (layer, elapsed, driftScale) => {
      const attr = layer.geo.getAttribute("position");
      const halfY = layer.spreadY / 2;
      for (let i = 0; i < layer.count; i++) {
        let y = attr.getY(i) - layer.speeds[i] * 0.016;
        let x =
          attr.getX(i) +
          Math.sin(elapsed * 0.7 + layer.phases[i]) * 0.0045 * driftScale;
        if (y < -halfY) {
          y = halfY;
          x = (Math.random() - 0.5) * layer.spreadX;
        }
        attr.setXY(i, x, y);
      }
      attr.needsUpdate = true;
    };

    const clock = new THREE.Clock();
    const renderFrame = () => {
      const elapsed = clock.getElapsedTime();
      smoothPointerX += (targetPointerX - smoothPointerX) * 0.045;
      smoothPointerY += (targetPointerY - smoothPointerY) * 0.045;

      if (!prefersReducedMotion) {
        // Gentle warm flicker on cottage windows
        windowGlowMat.emissiveIntensity = 1.65 + Math.sin(elapsed * 2.4) * 0.2;

        // Floating sky star ornaments
        skyStars.forEach((s) => {
          s.group.rotation.z = elapsed * 0.45 + s.phase;
          s.group.rotation.y = Math.sin(elapsed * 0.7 + s.phase) * 0.35;
          s.group.position.y = s.baseY + Math.sin(elapsed * 1.1 + s.phase) * 0.12;
        });

        // Multi-depth 3D snowfall + parallax drift
        updateLayer(snowMid, elapsed, 1.0);
        updateLayer(snowFore, elapsed, 1.6);
        updateLayer(goldBokeh, elapsed, 0.7);
        snowFore.pts.position.x = -smoothPointerX * 0.45;
        snowMid.pts.position.x = -smoothPointerX * 0.22;
      }

      // Interactive camera orbit across the winter village (keeps upper sky clear for text)
      camera.position.x = smoothPointerX * 0.85;
      camera.position.y = 1.8 - smoothPointerY * 0.28;
      camera.lookAt(0, 0.35, 0);
      renderer.render(scene, camera);
      requestAnimationFrame(renderFrame);
    };
    renderFrame();
  }
}
