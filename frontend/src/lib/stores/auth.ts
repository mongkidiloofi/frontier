import { writable } from 'svelte/store';
import { supabase } from '$lib/supabaseClient';
import type { Session, User } from '@supabase/supabase-js';

// Define the shape of our auth store
interface AuthState {
  session: Session | null;
  user: User | null;
  loading: boolean;
}

// Create a writable store with an initial state
const { subscribe, set } = writable<AuthState>({ 
  session: null, 
  user: null, 
  loading: true 
});

// The public auth store object
export const auth = {
  subscribe,

  // This function will be called once when the app starts
  initialize: async () => {
    // Get the initial session
    const { data: { session } } = await supabase.auth.getSession();
    set({ session, user: session?.user ?? null, loading: false });

    // Listen for changes in authentication state (login, logout, etc.)
    supabase.auth.onAuthStateChange((_event, session) => {
      set({ session, user: session?.user ?? null, loading: false });
    });
  }
};