import type { Metadata, Viewport } from "next";
import { Fraunces, Geist } from "next/font/google";
import { Nav } from "@/components/Nav";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const fraunces = Fraunces({ variable: "--font-fraunces", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Café Assistant",
  description: "Reminds you, suggests posts and writes them for you.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#fbf5ec" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${geistSans.variable} ${fraunces.variable} h-full antialiased`}>
      <body className="font-sans">
        <div className="relative mx-auto flex min-h-dvh max-w-md flex-col bg-cream shadow-xl">
          <main className="flex-1 pb-24">{children}</main>
          <Nav />
        </div>
      </body>
    </html>
  );
}
