import { useId } from "react";

import { cn } from "../lib/utils";

/**
 * Anket Tarama logosu (#120): kalın A ve ortasındaki turuncu çizgi.
 * Çizgi tarayıcı ışığıdır; `taraniyor` açıkken A'nın üzerinde aşağı yukarı gezer.
 * `tekGecis` açıkken bileşen her takıldığında (sayfa açılışı, sekme geçişi) ışık bir kez
 * yukarıdan aşağı geçip yerine oturur.
 */
export function Logo({
  taraniyor = false,
  tekGecis = false,
  className,
}: {
  taraniyor?: boolean;
  tekGecis?: boolean;
  className?: string;
}) {
  const isikSinifi = taraniyor ? "logo-tarama-isigi" : tekGecis ? "logo-tek-gecis" : undefined;
  const kimlik = useId().replace(/:/g, "");
  return (
    <svg
      viewBox="0 0 200 210"
      role="img"
      aria-label={taraniyor ? "Anket Tarama logosu, tarama sürüyor" : "Anket Tarama logosu"}
      className={cn("shrink-0 overflow-hidden", className)}
    >
      <defs>
        <linearGradient id={`iz-${kimlik}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#ff6b1a" stopOpacity="0" />
          <stop offset="1" stopColor="#ff6b1a" stopOpacity="0.45" />
        </linearGradient>
        <clipPath id={`cerceve-${kimlik}`}>
          <rect width="200" height="210" />
        </clipPath>
      </defs>
      <path
        d="M78 14 H122 L180 200 H138 L100 74 L62 200 H20 Z"
        fill="#16307f"
        stroke="#e2e8f0"
        strokeWidth="3"
        strokeLinejoin="round"
      />
      <g clipPath={`url(#cerceve-${kimlik})`}>
        <g className={isikSinifi}>
          {(taraniyor || tekGecis) && <rect className={tekGecis && !taraniyor ? "logo-tek-gecis-iz" : undefined} x="6" y="90" width="188" height="44" fill={`url(#iz-${kimlik})`} />}
          <rect x="0" y="132" width="200" height="13" rx="6.5" fill="#ff6b1a" />
          <rect x="0" y="136" width="200" height="5" rx="2.5" fill="#ffd2b8" />
        </g>
      </g>
    </svg>
  );
}
