/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        forest: {
          50: "#f1f8f5",
          100: "#d8f3dc",
          200: "#b7e4c7",
          400: "#52b788",
          500: "#40916c",
          700: "#2d6a4f",
          800: "#1b4332",
          900: "#122d22",
          950: "#0b1c15",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
      },
      keyframes: {
        fadeSlideUp: {
          "0%": { opacity: "0", transform: "translateY(10px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        "fade-slide-up": "fadeSlideUp 0.35s ease-out forwards",
      },
    },
  },
  plugins: [],
};
