import React, { useRef, useMemo } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import * as THREE from "three";
function Contours({ c }) {
  const obj = useRef();
  const geometry = useMemo(() => {
    const pos = [],
      color = [];
    for (let j = 0; j < 72; j++) {
      let t = j / 71,
        rad = 0.39 + 1.22 * Math.sin(Math.PI * t) ** 0.65;
      const tint = new THREE.Color(j < 48 ? "#26ccb6" : "#de7897").lerp(
        new THREE.Color("#fff6cc"),
        j % 8 === 0 ? 0.84 : t * 0.26,
      );
      for (let i = 0; i < 160; i++)
        for (let v of [i, i + 1]) {
          const a = (v / 160) * Math.PI * 2,
            r =
              rad *
              (1 +
                0.17 * Math.cos(3 * a + t * c.shared.length) +
                0.06 * Math.sin(6 * a + 2 * t));
          pos.push(
            r * Math.sin(a),
            r * Math.cos(a),
            (t - 0.5) * 2.1 + 0.2 * Math.sin(a * 3 + t * 5),
          );
          color.push(...tint.toArray());
        }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute("color", new THREE.Float32BufferAttribute(color, 3));
    return g;
  }, [c]);
  useFrame((state, dt) => {
    obj.current.rotation.z += Math.min(dt, 0.1) * 0.16;
    obj.current.rotation.x = THREE.MathUtils.lerp(
      obj.current.rotation.x,
      state.pointer.y * 0.55 + 0.28,
      0.06,
    );
    obj.current.rotation.y = THREE.MathUtils.lerp(
      obj.current.rotation.y,
      state.pointer.x * 0.9 + 0.26,
      0.06,
    );
  });
  return (
    <lineSegments geometry={geometry} ref={obj}>
      <lineBasicMaterial vertexColors transparent opacity={0.72} />
    </lineSegments>
  );
}
export default function Sculpture({ c }) {
  return (
    <Canvas dpr={[1, 1.5]} camera={{ position: [0, 0, 6], fov: 45 }}>
      <Contours c={c} />
    </Canvas>
  );
}
