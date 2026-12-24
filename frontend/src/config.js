// Set VITE_API_URL to use another backend. "npm run dev" reads it from .env.development.
const API_URL = import.meta.env.VITE_API_URL || 'https://vaderai-backend.onrender.com'

export default API_URL
