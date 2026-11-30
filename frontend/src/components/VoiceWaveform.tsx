import { motion } from "framer-motion";
import { cn } from "../lib/utils";

interface VoiceWaveformProps {
  state: "idle" | "listening" | "thinking" | "speaking";
  bars?: number;
  className?: string;
}

export function VoiceWaveform({ state, bars = 18, className }: VoiceWaveformProps) {
  const items = Array.from({ length: bars }, (_, idx) => {
    const center = (bars - 1) / 2;
    const dist = Math.abs(idx - center) / center;
    const baseHeight = Math.max(0.22, 1 - dist * 0.72);
    return { idx, baseHeight };
  });

  return (
    <div className={cn("flex items-center justify-center gap-[3px] h-10", className)}>
      {items.map(({ idx, baseHeight }) => {
        const active = state === "listening" || state === "speaking";
        const thinking = state === "thinking";
        const peak = Math.round(baseHeight * (state === "speaking" ? 36 : 28));
        const low = Math.max(4, Math.round(baseHeight * 10));

        return (
          <motion.span
            key={idx}
            className={cn(
              "w-[2.5px] rounded-full transition-colors duration-300",
              state === "speaking"
                ? "bg-emerald-400"
                : state === "listening"
                  ? "bg-zinc-100"
                  : state === "thinking"
                    ? "bg-amber-400/80"
                    : "bg-zinc-700"
            )}
            animate={
              active
                ? {
                    height: [low, peak, Math.max(5, Math.round(peak * 0.45)), Math.round(peak * 0.85), low],
                  }
                : thinking
                  ? {
                      height: [6, 14, 6],
                      opacity: [0.4, 1, 0.4],
                    }
                  : { height: Math.max(4, Math.round(baseHeight * 8)), opacity: 0.5 }
            }
            transition={
              active
                ? {
                    duration: 0.85 + (idx % 5) * 0.14,
                    repeat: Infinity,
                    ease: "easeInOut",
                    delay: (idx % 6) * 0.06,
                  }
                : thinking
                  ? {
                      duration: 1.1,
                      repeat: Infinity,
                      ease: "easeInOut",
                      delay: idx * 0.05,
                    }
                  : { duration: 0.35 }
            }
          />
        );
      })}
    </div>
  );
}
