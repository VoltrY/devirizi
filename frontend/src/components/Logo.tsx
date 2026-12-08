/* eslint-disable @next/next/no-img-element */
// Onaylı Devirİzi logosu. Görsel yeniden çizilmez; yalnızca dosyadan gösterilir.
// logo.png: yatay logo (1865×390). logo-isaret.png: yalnız işaret (505×375).

export function LogoMark({ size = 20 }: { size?: number }) {
  return <img src="/logo-isaret.png" alt="" aria-hidden="true" width={Math.round((size * 505) / 375)} height={size} style={{ height: size, width: "auto" }} />;
}

export function Logo({ height = 26 }: { height?: number }) {
  return <img src="/logo.png" alt="Devirİzi" width={Math.round((height * 1865) / 390)} height={height} style={{ height, width: "auto" }} />;
}
