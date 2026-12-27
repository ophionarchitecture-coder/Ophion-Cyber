/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#0a0d10",
        panel: "#12181d",
        panel2: "#171f26",
        line: "#26323d",
        text: "#edf3f6",
        muted: "#9aa8b3",
        accent: "#c7f36a",
        accent2: "#7ee0c4",
        danger: "#ff7b72",
        warn: "#f2c46d",
      },
      fontFamily: {
        sans: ["Aptos", "Segoe UI", "IBM Plex Sans", "ui-sans-serif", "system-ui"],
        display: ["Aptos Display", "Space Grotesk", "Segoe UI", "ui-sans-serif", "system-ui"],
        mono: ["IBM Plex Mono", "Cascadia Mono", "Consolas", "ui-monospace", "monospace"],
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(199,243,106,0.18), 0 20px 60px rgba(0,0,0,0.35)",
      },
    },
  },
  plugins: [],
};
