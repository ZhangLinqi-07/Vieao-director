// Three.js + GSAP + D3. Keep rendering deterministic by seeking a paused timeline.
import * as THREE from "three";
import { gsap } from "gsap";
import { scaleLinear } from "d3";

export function create(canvas, { width, height, frames, look }) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  renderer.setSize(width, height, false);
  const scene = new THREE.Scene(),
    a = width / height;
  const camera = new THREE.PerspectiveCamera(34, a, 0.1, 100);
  camera.position.set(0, 1.4, 7.3 / Math.min(1, a));
  camera.lookAt(0, 0, 0);
  scene.background = new THREE.Color(look.palette.ground);
  const stack = new THREE.Group();
  const color = scaleLinear().domain([0, 26]).range([look.palette.accent, look.palette.secondary]);
  const shape = new THREE.BoxGeometry(0.08, 0.08, 2.5);
  const n = 27;
  for (let i = 0; i < n; i++) {
    const m = new THREE.Mesh(
      shape,
      new THREE.MeshStandardMaterial({ color: color(i), roughness: 0.32, metalness: 0.2 }),
    );
    m.position.x = (i - 13) * 0.136;
    m.rotation.x = i * 0.12;
    stack.add(m);
  }
  scene.add(stack, new THREE.HemisphereLight(0xffffff, 0xaabbdd, 1.5));
  const key = new THREE.DirectionalLight(0xfff9ed, 2.9);
  key.position.set(1, 4, 3);
  scene.add(key);
  const tl = gsap
    .timeline({ paused: true })
    .fromTo(
      stack.rotation,
      { x: 0.1, y: -0.63, z: -0.25 },
      { x: 1.18, y: 0.42, z: 0.24, ease: "power2.inOut", duration: 1 },
    );
  return (t, i) => {
    tl.progress(i / Math.max(1, frames - 1));
    stack.children.forEach((m, k) => {
      m.rotation.x = k * 0.12 + t * 1.9;
    });
    renderer.render(scene, camera);
  };
}
