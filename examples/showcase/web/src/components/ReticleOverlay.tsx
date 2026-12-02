import { useCallback, useEffect, useRef, useState } from "react";
import gsap from "gsap";

export interface ReticleController {
  pulseElement: (el: HTMLElement | null, label?: string) => void;
  showToast: (text: string) => void;
}

export function useReticleOverlay(accent: "amber" | "cyan" = "amber"): {
  controller: ReticleController;
  overlayProps: {
    reticleRef: React.RefObject<HTMLDivElement | null>;
    toastText: string | null;
    accent: "amber" | "cyan";
  };
} {
  const reticleRef = useRef<HTMLDivElement | null>(null);
  const [toastText, setToastText] = useState<string | null>(null);
  const toastTimerRef = useRef<number | null>(null);

  const showToast = useCallback((text: string) => {
    setToastText(text);
    if (toastTimerRef.current !== null) {
      window.clearTimeout(toastTimerRef.current);
    }
    toastTimerRef.current = window.setTimeout(() => setToastText(null), 2400);
  }, []);

  const spawnRipple = useCallback(
    (x: number, y: number) => {
      const reticle = reticleRef.current;
      if (reticle) {
        reticle.style.left = `${x}px`;
        reticle.style.top = `${y}px`;
        gsap.fromTo(
          reticle,
          { opacity: 1, scale: 1.55 },
          { opacity: 0, scale: 0.9, duration: 0.85, ease: "power2.out" },
        );
      }
      for (const extra of ["", "outer"]) {
        const rip = document.createElement("div");
        rip.className = [
          "ripple",
          accent === "cyan" ? "cyan" : "",
          extra,
        ]
          .filter(Boolean)
          .join(" ");
        rip.style.left = `${x}px`;
        rip.style.top = `${y}px`;
        document.body.appendChild(rip);
        window.setTimeout(() => rip.remove(), 950);
      }
    },
    [accent],
  );

  const pulseElement = useCallback(
    (el: HTMLElement | null, label?: string) => {
      if (label) showToast(label);
      if (!el) return;
      const rect = el.getBoundingClientRect();
      const tx = rect.left + rect.width * 0.5;
      const ty = rect.top + rect.height * 0.5;
      const reticle = reticleRef.current;
      if (reticle) {
        gsap.to(reticle, {
          left: `${tx}px`,
          top: `${ty}px`,
          opacity: 1,
          scale: 1.15,
          duration: 0.34,
          ease: "power2.out",
          onComplete: () => {
            spawnRipple(tx, ty);
            gsap.fromTo(el, { scale: 0.94 }, { scale: 1, duration: 0.3, ease: "back.out(2)" });
          },
        });
      } else {
        spawnRipple(tx, ty);
      }
    },
    [showToast, spawnRipple],
  );

  useEffect(() => {
    const onDown = (ev: PointerEvent) => spawnRipple(ev.clientX, ev.clientY);
    document.addEventListener("pointerdown", onDown);
    return () => {
      document.removeEventListener("pointerdown", onDown);
      if (toastTimerRef.current !== null) {
        window.clearTimeout(toastTimerRef.current);
      }
    };
  }, [spawnRipple]);

  return {
    controller: { pulseElement, showToast },
    overlayProps: { reticleRef, toastText, accent },
  };
}

export function ReticleOverlay({
  reticleRef,
  toastText,
  accent,
}: {
  reticleRef: React.RefObject<HTMLDivElement | null>;
  toastText: string | null;
  accent: "amber" | "cyan";
}) {
  return (
    <>
      {toastText && (
        <div className={`action-toast mono ${accent === "cyan" ? "cyan" : ""}`}>{toastText}</div>
      )}
      <div ref={reticleRef} className={`reticle ${accent === "cyan" ? "cyan" : ""}`} />
    </>
  );
}
