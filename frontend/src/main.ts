import './global.css';
import { mount } from 'svelte';
import App from './App.svelte';
import { auth } from './lib/stores/auth';

/**
 * Initialize the authentication store.
 * This sets up a listener that keeps the app's auth state
 * in sync with the Supabase session (e.g., when a user logs in or out).
 * It's crucial to call this before the app is mounted.
 */
auth.initialize();

// Find the root element in your index.html where the app will be attached.
const appRoot = document.getElementById('app');

// A safety check to ensure the app has a place to mount.
if (!appRoot) {
  throw new Error("Fatal Error: The root element with id 'app' was not found in the DOM. The application cannot mount.");
}

// Mount the main App component to the target element.
const app = mount(App, {
  target: appRoot,
});

// Export the app instance (standard practice).
export default app;