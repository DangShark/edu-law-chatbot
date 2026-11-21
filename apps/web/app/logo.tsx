import Image from "next/image";

/** The app logo (`public/logo.png`). Decorative: the name next to it already says what it is. */
export function Logo({ size, className }: { size: number; className?: string }) {
  return <Image src="/logo.png" alt="" width={size} height={size} className={className} priority />;
}
