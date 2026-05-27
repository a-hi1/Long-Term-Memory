import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "长期记忆 AI 助手",
  description: "具备持久记忆的 AI 助手",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN" className="dark">
      <body>{children}</body>
    </html>
  );
}
