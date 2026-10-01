import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Edu-Law | Adaptive workflow demo",
  description: "Bản demo hỏi đáp quy chế đào tạo ĐHQGHN có kiểm chứng nguồn.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="vi"><body>{children}</body></html>;
}
