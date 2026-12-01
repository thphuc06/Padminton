import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // Locally, the VITE_* variables come from the .env at the repository root
  // (written by scripts/local_env.py). On Vercel they come from the project settings.
  envDir: '../..',
  server: { port: 5173 },
})
