/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{vue,js}"],
  theme: {
    extend: {
      colors: {
        banter: {
          sidebar: "#2B2138",
          sidebarhover: "#3A2C49",
          sidebaractive: "#6D28D9",
          accent: "#7C3AED",
          green: "#16A34A",
          mention: "#FDE68A",
        },
      },
    },
  },
  plugins: [],
};
