import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "system-ui", "sans-serif"],
        display: ['"Space Grotesk"', '"Plus Jakarta Sans"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
      colors: {
        obsidian: "#060913",
        canvas: "#060913",
        surface: "rgba(15, 23, 42, 0.70)",
        borderSubtle: "rgba(255, 255, 255, 0.10)",
        indigoPrimary: "#6366F1",
        hindsightCyan: "#06B6D4",
        verifiedEmerald: "#10B981",
        trapRose: "#F43F5E",
        warningAmber: "#F59E0B",
      },
      boxShadow: {
        card: "0 20px 50px rgba(0, 0, 0, 0.55)",
        elevated: "0 24px 60px rgba(99, 102, 241, 0.22)",
      },
    },
  },
  plugins: [],
};

export default config;
