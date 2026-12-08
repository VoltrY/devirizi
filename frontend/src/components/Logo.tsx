// DESIGN.md §8: iki kayıt çizgisi; üst çizgi devreden, alt çizgi devralan.
// Dikey bağlantı aktarımı, alt çizginin sonundaki nokta doğrulamayı gösterir.
export function LogoMark({ size = 20, color = "currentColor" }: { size?: number; color?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <path d="M3 5.5H10.5V14.5H14" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M3 14.5H7" stroke={color} strokeWidth="2" strokeLinecap="round" />
      <circle cx="16.5" cy="14.5" r="1.75" fill={color} />
    </svg>
  );
}

export function Logo({ size = 20 }: { size?: number }) {
  return (
    <span className="inline-flex items-center gap-2 text-brand">
      <LogoMark size={size} />
      <span className="text-[15px] font-semibold tracking-[-0.01em] text-ink">Devirİzi</span>
    </span>
  );
}
