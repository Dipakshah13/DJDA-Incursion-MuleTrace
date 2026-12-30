import { useEffect } from "react";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";
import "lenis/dist/lenis.css";
gsap.registerPlugin(ScrollTrigger);
export default function TrailMotion({ page, reduce, lock }) {
  useEffect(() => {
    if (reduce || lock) return;
    const lenis = new Lenis({
      autoRaf: true,
      lerp: 0.135,
      anchors: true,
      prevent: (node) =>
        node.closest?.("dialog,.inspector,.timeline,.map") != null,
    });
    lenis.on("scroll", ScrollTrigger.update);
    return () => lenis.destroy();
  }, [page, reduce, lock]);
  useEffect(() => {
    if (reduce) return;
    const ctx = gsap.context(() => {
      const story = document.querySelector(".scrollarea");
      if (story) {
        gsap.fromTo(
          ".chapter .overline",
          { letterSpacing: ".32em", opacity: 0 },
          {
            letterSpacing: ".14em",
            opacity: 1,
            scrollTrigger: {
              trigger: story,
              start: "top 77%",
              end: "top 24%",
              scrub: 0.3,
            },
          },
        );
        gsap.fromTo(
          ".board .network",
          { rotateY: -10, z: -30 },
          {
            rotateY: 9,
            z: 18,
            ease: "none",
            scrollTrigger: {
              trigger: story,
              start: "top top",
              end: "bottom bottom",
              scrub: 0.4,
            },
          },
        );
      }
    });
    const id = requestAnimationFrame(() => ScrollTrigger.refresh());
    return () => {
      cancelAnimationFrame(id);
      ctx.revert();
    };
  }, [page, reduce]);
  return null;
}
