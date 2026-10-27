import { useEffect, useState } from "react";

const secondsLeft = (until: number | null) => (until === null ? 0 : Math.max(0, Math.ceil((until - Date.now()) / 1000)));

/** until(ms 시각)까지 남은 초. null이거나 지났으면 0. 매 렌더에 지금 시각으로 계산하고, 1초마다 다시 그린다. */
export function useCountdown(until: number | null): number {
  const [, setTick] = useState(0);
  useEffect(() => {
    if (until === null) return;
    const id = setInterval(() => {
      setTick((t) => t + 1);
      if (Date.now() >= until) clearInterval(id);
    }, 1000);
    return () => clearInterval(id);
  }, [until]);
  return secondsLeft(until);
}

/** 3600 → "1시간 0분", 900 → "15분 0초", 42 → "42초" */
export const formatWait = (sec: number) =>
  sec >= 3600 ? `${Math.floor(sec / 3600)}시간 ${Math.floor((sec % 3600) / 60)}분` : sec >= 60 ? `${Math.floor(sec / 60)}분 ${sec % 60}초` : `${sec}초`;

/** 42 → "0:42", 600 → "10:00" — 버튼 옆 짧은 표시용 (06b "다시 받기 · 0:42 후") */
export const formatClock = (sec: number) => `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`;
