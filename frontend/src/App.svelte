<script lang="ts">
  import Router, { push } from 'svelte-spa-router';
  import { routes } from './routes';
  import { auth } from './lib/stores/auth';
  import { supabase } from './lib/supabaseClient';

  // Handles the sign-out process and redirects the user to the homepage.
  const handleSignOut = async () => {
    await supabase.auth.signOut();
    push('/'); // Redirect to home after signing out
  };
</script>

<main>
  <header>
    <nav>
      <a href="/#/" class="brand"><h1>frontier</h1></a>

      <!-- This div will contain all authentication-related controls -->
      <div class="auth-controls">
        {#if $auth.loading}
          <!-- Show a simple loading text while checking the session -->
          <span>Loading...</span>
        {:else if $auth.user}
          <!-- Show these controls when the user is logged in -->
          <a href="/#/account">My Account</a>
          <button on:click={handleSignOut}>Sign Out</button>
        {:else}
          <!-- Show these links when the user is logged out -->
          <a href="/#/login">Login</a>
          <a href="/#/register">Register</a>
        {/if}
      </div>
    </nav>
  </header>
  
  <!-- The router renders the current page's content here -->
  <Router {routes} />
</main>

<style>
  main {
    max-width: var(--container-width, 1100px);
    margin: 0 auto;
    padding: var(--space-16, 4rem) var(--space-4, 1rem);
  }

  /* --- HEADER & NAVIGATION STYLES --- */
  header {
    margin-bottom: var(--space-16, 4rem);
  }

  nav {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }

  .brand h1 {
    font-size: var(--font-size-2xl, 1.5rem);
    font-weight: 500;
    letter-spacing: 0.5px;
    margin: 0; /* Remove default margin */
  }

  /* Remove underline from the brand link */
  .brand {
    text-decoration: none;
    color: inherit;
  }

  .auth-controls {
    display: flex;
    align-items: center;
    gap: var(--space-4, 1rem);
  }

  .auth-controls a {
    text-decoration: none;
    color: var(--color-primary, #333);
    font-weight: 500;
  }
  .auth-controls a:hover {
    text-decoration: underline;
  }

  .auth-controls button {
    background: none;
    border: none;
    padding: 0;
    font-family: inherit;
    font-size: inherit;
    font-weight: 500;
    color: var(--color-primary, #333);
    cursor: pointer;
  }
  .auth-controls button:hover {
    text-decoration: underline;
  }
</style>