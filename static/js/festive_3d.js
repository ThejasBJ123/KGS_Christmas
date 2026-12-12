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
    const height = container.clientHeight || 640;

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 100);
    camera.position.set(0, 1.2, 10.5);

    const ambientLight = new THREE.AmbientLight(0xd8f3dc, 0.75);
    scene.add(ambientLight);

    const keyLight = new THREE.PointLight(0xffd166, 28, 30, 1.5);
    keyLight.position.set(4, 6, 6);
    scene.add(keyLight);

    const rimLight = new THREE.PointLight(0x52b788, 18, 28, 1.6);
    rimLight.position.set(-6, 3, -4);
    scene.add(rimLight);

    const crimsonAccent = new THREE.PointLight(0xd62839, 10, 20, 1.6);
    crimsonAccent.position.set(0, -2, 5);
    scene.add(crimsonAccent);

    const festiveGroup = new THREE.Group();
    const updateGroupOffset = (w) => {
      festiveGroup.position.x = w >= 1024 ? 3.1 : 0;
      festiveGroup.position.y = w >= 1024 ? 0.35 : -0.15;
      festiveGroup.scale.setScalar(w >= 1024 ? 1.06 : 0.78);
    };
    updateGroupOffset(width);
    scene.add(festiveGroup);

    const treeMat = new THREE.MeshStandardMaterial({
      color: 0x146c43,
      roughness: 0.38,
      metalness: 0.22,
    });
    const goldMat = new THREE.MeshStandardMaterial({
      color: 0xf4d56d,
      emissive: 0x7a5708,
      emissiveIntensity: 0.6,
      roughness: 0.2,
      metalness: 0.9,
    });
    const fairyLightMat = new THREE.MeshStandardMaterial({
      color: 0xfff3c4,
      emissive: 0xffd166,
      emissiveIntensity: 1.4,
      roughness: 0.15,
    });
    const crimsonMat = new THREE.MeshStandardMaterial({
      color: 0xb92b40,
      emissive: 0x450912,
      emissiveIntensity: 0.3,
      roughness: 0.25,
      metalness: 0.65,
    });
    const emeraldGiftMat = new THREE.MeshStandardMaterial({
      color: 0x19633f,
      roughness: 0.3,
      metalness: 0.45,
    });
    const trunkMat = new THREE.MeshStandardMaterial({
      color: 0x4a2c18,
      roughness: 0.85,
    });

    const trunk = new THREE.Mesh(
      new THREE.CylinderGeometry(0.28, 0.36, 0.9, 16),
      trunkMat
    );
    trunk.position.y = -1.7;
    festiveGroup.add(trunk);

    const baseRing = new THREE.Mesh(
      new THREE.TorusGeometry(2.15, 0.045, 16, 64),
      goldMat
    );
    baseRing.rotation.x = Math.PI / 2;
    baseRing.position.y = -2.15;
    festiveGroup.add(baseRing);

    const layers = [
      { radius: 1.85, height: 1.7, y: -0.75 },
      { radius: 1.48, height: 1.55, y: 0.2 },
      { radius: 1.1, height: 1.35, y: 1.05 },
      { radius: 0.72, height: 1.05, y: 1.82 },
    ];
    layers.forEach((l) => {
      const cone = new THREE.Mesh(
        new THREE.ConeGeometry(l.radius, l.height, 24),
        treeMat
      );
      cone.position.y = l.y;
      festiveGroup.add(cone);
    });

    const star = new THREE.Mesh(new THREE.OctahedronGeometry(0.36, 0), goldMat);
    star.position.y = 2.58;
    festiveGroup.add(star);

    const starHalo = new THREE.Mesh(
      new THREE.TorusGeometry(0.5, 0.025, 12, 36),
      goldMat
    );
    starHalo.position.y = 2.58;
    festiveGroup.add(starHalo);

    const ornamentGeo = new THREE.SphereGeometry(0.12, 18, 18);
    const fairyGeo = new THREE.SphereGeometry(0.055, 12, 12);
    for (let i = 0; i < 24; i++) {
      const t = i / 23;
      const y = -1.2 + t * 3.15;
      const radius = 1.75 * (1 - t * 0.72);
      const angle = i * 1.45;
      const isFairy = i % 3 === 1;
      const mesh = new THREE.Mesh(
        isFairy ? fairyGeo : ornamentGeo,
        isFairy ? fairyLightMat : i % 2 === 0 ? goldMat : crimsonMat
      );
      mesh.position.set(Math.cos(angle) * radius, y, Math.sin(angle) * radius);
      festiveGroup.add(mesh);
    }

    const gifts = [];
    const giftSpecs = [
      { pos: new THREE.Vector3(-2.1, -1.65, 1.15), size: [0.68, 0.54, 0.68], mat: crimsonMat, phase: 0 },
      { pos: new THREE.Vector3(2.05, -1.7, 0.95), size: [0.58, 0.62, 0.58], mat: emeraldGiftMat, phase: 1.8 },
      { pos: new THREE.Vector3(-2.55, 0.85, -0.4), size: [0.46, 0.46, 0.46], mat: goldMat, phase: 3.1 },
      { pos: new THREE.Vector3(2.45, 1.15, 0.4), size: [0.42, 0.42, 0.42], mat: crimsonMat, phase: 4.4 },
    ];
    giftSpecs.forEach((spec, idx) => {
      const g = new THREE.Group();
      const [bw, bh, bd] = spec.size;
      const rMat = spec.mat === goldMat ? crimsonMat : goldMat;
      const boxMesh = new THREE.Mesh(new THREE.BoxGeometry(bw, bh, bd), spec.mat);
      const r1 = new THREE.Mesh(
        new THREE.BoxGeometry(bw + 0.03, bh + 0.03, bd * 0.18),
        rMat
      );
      const r2 = new THREE.Mesh(
        new THREE.BoxGeometry(bw * 0.18, bh + 0.03, bd + 0.03),
        rMat
      );
      const bow = new THREE.Mesh(
        new THREE.TorusKnotGeometry(bw * 0.16, 0.035, 32, 8),
        rMat
      );
      bow.position.y = bh / 2 + 0.08;
      g.add(boxMesh, r1, r2, bow);
      g.position.copy(spec.pos);
      g.rotation.set(0.15, idx * 0.9, 0.08);
      festiveGroup.add(g);
      gifts.push({ group: g, basePos: spec.pos.clone(), phase: spec.phase, speed: 0.9 + idx * 0.15 });
    });

    const snowCount = 360;
    const snowPositions = new Float32Array(snowCount * 3);
    const snowSpeeds = new Float32Array(snowCount);
    for (let i = 0; i < snowCount; i++) {
      snowPositions[i * 3] = (Math.random() - 0.5) * 24;
      snowPositions[i * 3 + 1] = (Math.random() - 0.5) * 14;
      snowPositions[i * 3 + 2] = (Math.random() - 0.5) * 14 - 2;
      snowSpeeds[i] = 0.4 + Math.random() * 0.9;
    }
    const snowGeo = new THREE.BufferGeometry();
    snowGeo.setAttribute("position", new THREE.BufferAttribute(snowPositions, 3));
    const snowField = new THREE.Points(
      snowGeo,
      new THREE.PointsMaterial({
        color: 0xfbf4dc,
        size: 0.09,
        transparent: true,
        opacity: 0.78,
        depthWrite: false,
      })
    );
    scene.add(snowField);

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
      updateGroupOffset(w);
    });
    resizeObserver.observe(container);

    const clock = new THREE.Clock();
    const renderFrame = () => {
      const elapsed = clock.getElapsedTime();
      smoothPointerX += (targetPointerX - smoothPointerX) * 0.05;
      smoothPointerY += (targetPointerY - smoothPointerY) * 0.05;

      if (!prefersReducedMotion) {
        festiveGroup.rotation.y = elapsed * 0.24 + smoothPointerX * 0.45;
        festiveGroup.rotation.x = smoothPointerY * 0.14;
        star.rotation.y = -elapsed * 1.1;
        star.rotation.z = Math.sin(elapsed * 1.6) * 0.15;
        starHalo.rotation.x = elapsed * 0.8;
        starHalo.rotation.y = elapsed * 0.5;

        gifts.forEach((gift, idx) => {
          gift.group.position.y =
            gift.basePos.y + Math.sin(elapsed * gift.speed + gift.phase) * 0.18;
          gift.group.rotation.y += 0.008 * (idx % 2 === 0 ? 1 : -1);
        });

        const posAttr = snowGeo.getAttribute("position");
        for (let i = 0; i < snowCount; i++) {
          let y = posAttr.getY(i) - snowSpeeds[i] * 0.018;
          let x = posAttr.getX(i) + Math.sin(elapsed * 0.6 + i) * 0.003;
          if (y < -7) {
            y = 7;
            x = (Math.random() - 0.5) * 24;
          }
          posAttr.setXY(i, x, y);
        }
        posAttr.needsUpdate = true;
      }

      camera.position.x = smoothPointerX * 0.65;
      camera.position.y = 1.2 - smoothPointerY * 0.4;
      camera.lookAt(festiveGroup.position.x * 0.35, 0.2, 0);
      renderer.render(scene, camera);
      requestAnimationFrame(renderFrame);
    };
    renderFrame();
  }
}
