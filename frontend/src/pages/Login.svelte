<script lang="ts">
  import { supabase } from '$lib/supabaseClient';
  import { push } from 'svelte-spa-router';

  let email = '';
  let password = '';
  let loading = false;
  let error: string | null = null;

  const handleLogin = async () => {
    loading = true;
    error = null;
    try {
      const { error: authError } = await supabase.auth.signInWithPassword({
        email,
        password,
      });
      if (authError) throw authError;
      // On success, the onAuthStateChange listener in auth.ts will update
      // the global state, and we can navigate home.
      push('/');
    } catch (e: any) {
      error = e.message;
    } finally {
      loading = false;
    }
  };
</script>

<div class="auth-container">
  <h2>Login</h2>
  <p>Sign in to your account to continue.</p>
  <form on:submit|preventDefault={handleLogin}>
    <div class="form-group">
      <label for="email">Email</label>
      <input id="email" type="email" bind:value={email} required />
    </div>
    <div class="form-group">
      <label for="password">Password</label>
      <input id="password" type="password" bind:value={password} required />
    </div>
    <button type="submit" disabled={loading}>
      {loading ? 'Logging in...' : 'Login'}
    </button>
    {#if error}
      <p class="error">{error}</p>
    {/if}
  </form>
  <p>Don't have an account? <a href="/#/register">Register</a></p>
</div>

<style>
  .auth-container { max-width: 400px; margin: 4rem auto; padding: 2rem; border: 1px solid #ccc; border-radius: 8px; }
  .form-group { margin-bottom: 1rem; }
  label { display: block; margin-bottom: 0.5rem; }
  input { width: 100%; padding: 0.5rem; }
  button { width: 100%; padding: 0.75rem; background-color: #333; color: white; border: none; cursor: pointer; }
  button:disabled { background-color: #888; }
  .error { color: red; margin-top: 1rem; }
</style>