import { renderTex, splitMath } from "@/lib/math";

/** One formula, drawn by KaTeX with `trust` off (lib/math.ts). */
export function MathView({ tex, display }: { tex: string; display: boolean }) {
  return <span className={display ? "math math-display" : "math"} dangerouslySetInnerHTML={{ __html: renderTex(tex, display) }} />;
}

/** Plain text whose formulas are drawn; everything else stays text that React escapes. */
export function MathText({ text }: { text: string }) {
  return (
    <>
      {splitMath(text).map((part, index) => (part.kind === "math"
        ? <MathView key={index} tex={part.tex} display={part.display} />
        : <span key={index}>{part.text}</span>))}
    </>
  );
}
