/**
 * Public app configuration (D-022). Values come from `.env` (EXPO_PUBLIC_* are inlined at build time).
 * Supabase region: us-east-2. The publishable key is meant to be public; row-level security protects data.
 */
export const SUPABASE_URL = process.env.EXPO_PUBLIC_SUPABASE_URL ?? '';
export const SUPABASE_KEY = process.env.EXPO_PUBLIC_SUPABASE_KEY ?? '';
export const backendConfigured = SUPABASE_URL.startsWith('https://') && SUPABASE_KEY.length > 0;
