import type { Metadata } from "next";
import { Be_Vietnam_Pro, Source_Serif_4 } from "next/font/google";
import { THEME_SCRIPT } from "@/lib/theme";
import "katex/dist/katex.min.css";
import "./globals.css";

const sans = Be_Vietnam_Pro({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600"],
  variable: "--font-sans",
  display: "swap",
});

const serif = Source_Serif_4({
  subsets: ["latin", "vietnamese"],
  variable: "--font-serif",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Hỏi đáp Quy chế đào tạo | Bản demo nghiên cứu",
  description: "Bản demo hỏi đáp quy chế đào tạo ĐHQGHN có trích dẫn và kiểm chứng nguồn.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  // THEME_SCRIPT sets data-theme before the first paint; suppressHydrationWarning lets React keep that value.
  return (
    <html lang="vi" className={`${sans.variable} ${serif.variable}`} data-theme="light" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
