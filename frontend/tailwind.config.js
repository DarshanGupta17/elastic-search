export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        primary: "#3ecf8e",
        "primary-deep": "#24b47e",
        ink: "#171717",
        "ink-mute": "#707070",
        "ink-mute-2": "#9a9a9a",
        "ink-faint": "#b2b2b2",
        canvas: "#ffffff",
        "canvas-soft": "#fafafa",
        "canvas-night": "#1c1c1c",
        hairline: "#dfdfdf",
        "hairline-strong": "#c7c7c7",
        "hairline-cool": "#ededed",
        success: "#24b47e",
        danger: "#ff2201",
        info: "#054cff",
      },
      fontFamily: {
        sans: ["Inter", "Helvetica Neue", "Helvetica", "Arial", "sans-serif"],
        mono: ["ui-monospace", "Menlo", "Monaco", "Consolas", "monospace"],
      },
      borderRadius: {
        btn: "6px",
        card: "12px",
      },
      boxShadow: {
        lift: "0 1px 3px rgba(0,0,0,0.06)",
        float: "0 8px 24px rgba(0,0,0,0.08)",
      },
    },
  },
  plugins: [],
};