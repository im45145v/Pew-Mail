/** Base URL of the Pew Mail backend, without a trailing slash. */
export const API_BASE_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '');
