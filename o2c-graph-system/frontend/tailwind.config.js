/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        dodge: {
          dark: '#0F0F0F',
          panel: '#1A1A1A',
          border: '#2A2A2A',
          accent: '#6366F1',
        }
      }
    }
  },
  plugins: [],
}
