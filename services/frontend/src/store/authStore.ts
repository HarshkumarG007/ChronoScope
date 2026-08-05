/** Global auth store — persists token to localStorage. */

import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface AuthState {
  token: string | null;
  username: string | null;
  setToken: (token: string, username: string) => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token: null,
      username: null,
      setToken: (token, username) => {
        localStorage.setItem('access_token', token);
        set({ token, username });
      },
      logout: () => {
        localStorage.removeItem('access_token');
        set({ token: null, username: null });
      },
    }),
    { name: 'chronoscope-auth' },
  ),
);
