/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#060913",
          900: "#0B1120",
          850: "#0F172A",
          800: "#131C31",
          700: "#1E293B",
        },
        accent: {
          purple: "#8B5CF6",
          purpleGlow: "#A78BFA",
          teal: "#14B8A6",
          tealGlow: "#2DD4BF",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
        mono: ["JetBrains Mono", "Fira Code", "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
