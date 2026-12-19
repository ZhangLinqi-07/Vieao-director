// WebGL product shot. A single embedded GLB is the only model input.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

export async function create(canvas, job) {
  const { width, height, frames, look, args = {}, reduced } = job;
  const buf = Uint8Array.from(atob(job._model), (x) => x.charCodeAt(0));
  const loader = new GLTFLoader();
  const asset = await loader.parseAsync(buf.buffer, "");
  const model = asset.scene;
  const { center, radius } = new THREE.Box3()
    .setFromObject(model, true)
    .getBoundingSphere(new THREE.Sphere());
  if (!Number.isFinite(radius) || radius <= 0) throw Error("Model has no visible geometry");
  const stage = new THREE.Group();
  model.position.sub(center);
  stage.add(model);
  stage.scale.setScalar(1 / radius);
  const scene = new THREE.Scene();
  const paper = new THREE.Color(job.tokens?.background ?? look.palette.ground);
  scene.background = paper;
  scene.add(stage);

  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    preserveDrawingBuffer: true,
  });
  renderer.setSize(width, height, false);
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.02;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  const studio = new RoomEnvironment();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(studio, 0.035).texture;
  scene.environmentIntensity = 0.78;
  studio.dispose();
  pmrem.dispose();

  const lifts = [];
  const bounds = new THREE.Box3().setFromObject(stage, true);
  const floorY = bounds.min.y - 0.002;
  model.traverse((node) => {
    if (node.isMesh) {
      node.castShadow = true;
      if (node.material?.name === "signal" && job.engine === "sculta") {
        node.material.color.set(job.tokens?.primary ?? look.palette.accent);
      }
    }
    // GLTFLoader sanitizes node.name for animation, but keeps its original label.
    const label = node.userData.name ?? node.name;
    if (label && Object.hasOwn(args.lift || {}, label)) {
      lifts.push([node, node.position.y, args.lift[label] * radius]);
    }
  });
  const floor = new THREE.Mesh(
    new THREE.PlaneGeometry(60, 60),
    new THREE.ShadowMaterial({ opacity: 0.16, color: 0x102134, depthWrite: false }),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = floorY;
  floor.receiveShadow = true;
  scene.add(floor);
  // A broad contact penumbra under the real projected key-light shadow.
  const contact = document.createElement("canvas");
  contact.width = contact.height = 256;
  const ctx = contact.getContext("2d");
  const g = ctx.createRadialGradient(128, 128, 0, 128, 128, 128);
  for (const [p, a] of [
    [0, 0.37],
    [0.52, 0.25],
    [0.68, 0.12],
    [0.83, 0.035],
    [1, 0],
  ])
    g.addColorStop(p, "rgba(16,23,38," + a + ")");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 256, 256);
  const extent = bounds.getSize(new THREE.Vector3());
  const base = new THREE.Mesh(
    new THREE.PlaneGeometry(extent.x * 1.48, extent.z * 1.48),
    new THREE.MeshBasicMaterial({
      map: new THREE.CanvasTexture(contact),
      transparent: true,
      depthWrite: false,
      toneMapped: false,
    }),
  );
  base.rotation.x = -Math.PI / 2;
  base.position.y = floorY + 0.001;
  scene.add(base);
  const key = new THREE.DirectionalLight(0xfff8f0, 1.65);
  key.position.set(-2.4, 5, 3.3);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  Object.assign(key.shadow.camera, { left: -2, right: 2, top: 2, bottom: -2, near: 0.1, far: 14 });
  key.shadow.normalBias = 0.003;
  key.shadow.radius = 6;
  key.shadow.camera.updateProjectionMatrix();
  const rim = new THREE.DirectionalLight(0xd9e7ff, 1.25);
  rim.position.set(1.3, 1, -3);
  scene.add(key, rim, new THREE.HemisphereLight(0xfffaff, 0xb3c3db, 0.45));
  const aspect = width / height;
  const camera = new THREE.PerspectiveCamera(29, aspect, 0.01, 250);
  const halfFov = Math.atan(Math.tan(THREE.MathUtils.degToRad(14.5)) * Math.min(1, aspect));
  const dist = 1.15 / Math.sin(halfFov);
  const rad = THREE.MathUtils.degToRad;
  const lerp = THREE.MathUtils.lerp;
  const apple = look.id === "apple";
  return (_time, index) => {
    const p = reduced ? 0.52 : index / Math.max(1, frames - 1);
    const t = THREE.MathUtils.smootherstep(p, 0.03, 0.94);
    const tilt = rad(
      lerp(
        args.elevation ?? (apple ? 17 : 28),
        args.endElevation ?? args.elevation ?? (apple ? 44 : 28),
        t,
      ),
    );
    const yaw = rad((args.start ?? -40) + (args.turn ?? (apple ? 108 : 360)) * t);
    const distance = dist / lerp(args.zoom ?? 1, args.endZoom ?? args.zoom ?? 1, t);
    camera.position.set(
      distance * Math.sin(yaw) * Math.cos(tilt),
      distance * Math.sin(tilt),
      distance * Math.cos(yaw) * Math.cos(tilt),
    );
    const phase =
      args.liftMotion === "cycle"
        ? THREE.MathUtils.smootherstep(Math.min(p, 1 - p), 0.01, 0.44)
        : args.liftMotion === "close"
          ? 1 - t
          : t;
    const maxLift = Math.max(0, ...Object.values(args.lift || {}));
    camera.lookAt(0, args.focus ?? maxLift * phase * 0.46, 0);
    for (const [node, origin, offset] of lifts) {
      node.position.y = origin + offset * phase;
    }
    renderer.render(scene, camera);
  };
}
